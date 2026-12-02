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
