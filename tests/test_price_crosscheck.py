"""Meta ::DEV26 — çapraz fiyat doğrulama testleri. Ağ YOK, emir YOK."""
from __future__ import annotations

from ui import price_crosscheck as pc


def test_crosscheck_statuses_with_fakes():
    # Uyumlu fiyatlar → OK
    r = pc.crosscheck("BTC_TRY", primary=lambda *_a: 100.0,
                      getter=lambda _u: {"price": "100.1"})
    assert r["ok"] is True and r["status"] == "OK"
    assert r["verdict"] == "NO-GO" and r["live_allowed"] is False
    assert r["deviation_pct"] == 0.1

    # Orta sapma → UYARI
    w = pc.crosscheck("BTC_TRY", primary=lambda *_a: 100.0,
                      getter=lambda _u: {"price": "101.0"})
    assert w["status"] == "UYARI"

    # Büyük sapma → SAPMA
    d = pc.crosscheck("BTC_TRY", primary=lambda *_a: 100.0,
                      getter=lambda _u: {"price": "110.0"})
    assert d["status"] == "SAPMA" and d["deviation_pct"] == 10.0

    # Veri yok → fail-closed
    m = pc.crosscheck("BTC_TRY", primary=lambda *_a: None,
                      getter=lambda _u: {"price": "100"})
    assert m["ok"] is False and m["status"] == "VERI_YOK"

    bad = pc.crosscheck("BTC_TRY", primary=lambda *_a: 100.0,
                        getter=lambda _u: {"price": "bozuk"})
    assert bad["status"] == "VERI_YOK"


def test_secondary_url_and_endpoint():
    seen = {}

    def fake(url):
        seen["url"] = url
        return {"price": "100.5"}

    assert pc.secondary_price("BTC_TRY", getter=fake) == 100.5
    assert "BTCTRY" in seen["url"] and "binance.tr" in seen["url"]

    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/price/check?symbol=ETH_TRY")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert r.json()["live_allowed"] is False and r.json()["symbol"] == "ETH_TRY"


def test_bybit_parse_ve_crosscheck_kaynagi():
    # Bybit gövdesi: USDT fiyat × kur → TRY
    data = {"result": {"list": [{"symbol": "BTCUSDT", "lastPrice": "100000"}]}}
    assert pc._parse_bybit_ticker(data) == 100000.0
    assert pc._parse_bybit_ticker({"result": {"list": []}}) is None
    assert pc._parse_bybit_ticker({"price": "5"}) is None

    def fake(url):
        if "bybit" in url:
            assert "BTCUSDT" in url and "category=spot" in url
            return data
        raise AssertionError("Bybit varken Binance TR'ye düşülmemeli")

    r = pc.crosscheck("BTC_TRY", primary=lambda *_a: 5_100_000.0,
                      getter=fake, rate_getter=lambda: 51.0)
    assert r["status"] == "OK" and r["secondary_source"] == "bybit"
    assert r["secondary"] == 5_100_000.0 and r["deviation_pct"] == 0.0
    assert r["live_allowed"] is False


def test_crosscheck_bybit_yoksa_binance_fallback():
    def fake(url):
        if "bybit" in url:
            return {"result": {"list": []}}
        return {"price": "100.1"}

    r = pc.crosscheck("BTC_TRY", primary=lambda *_a: 100.0, getter=fake,
                      rate_getter=lambda: 51.0)
    assert r["secondary_source"] == "binance_tr" and r["status"] == "OK"
