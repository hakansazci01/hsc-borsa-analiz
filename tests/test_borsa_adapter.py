"""Çok borsa adapteri testleri (ağ YOK: sahte getter)."""
from __future__ import annotations

from ui import borsa_adapter as ba


def _fake(veri):
    return lambda url: veri[("okx" if "okx" in url else
                            "bybit" if "bybit" in url else
                            "kraken" if "kraken" in url else "binance")]


BINANCE = {"price": "100.5"}
BYBIT = {"result": {"list": [{"lastPrice": "100.7"}]}}
OKX = {"data": [{"last": "101.0"}]}
KRAKEN = {"result": {"XXBTZUSD": {"c": ["100.9", "1"]}}}


def test_fiyat_her_borsa():
    get = _fake({"binance": BINANCE, "bybit": BYBIT, "okx": OKX, "kraken": KRAKEN})
    b = ba.fiyat("BTC_USDT", "binance", getter=get)
    assert b["ok"] and b["fiyat"] == 100.5 and b["sembol"] == "BTC/USDT"
    assert ba.fiyat("BTCUSDT", "bybit", getter=get)["fiyat"] == 100.7
    assert ba.fiyat("BTC/USDT", "okx", getter=get)["fiyat"] == 101.0
    k = ba.fiyat("BTCUSDT", "kraken", getter=get)
    assert k["ok"] and k["fiyat"] == 100.9
    for r in (b, k):
        assert r["live_allowed"] is False and r["go"] is False


def test_hatalar_fail_closed():
    assert ba.fiyat("BTCUSDT", "yokborsa")["ok"] is False
    assert ba.fiyat("??", "okx")["ok"] is False
    get = _fake({"binance": {"price": "0"}})
    assert ba.fiyat("BTCUSDT", "binance", getter=get)["ok"] is False

    def patla(url):
        raise OSError("ağ yok")

    r = ba.fiyat("BTCUSDT", "okx", getter=patla)
    assert r["ok"] is False and r["reason"].startswith("veri_yok")


def test_karsilastir_sapma():
    get = _fake({"binance": BINANCE, "bybit": BYBIT, "okx": OKX})
    k = ba.karsilastir("BTCUSDT", getter=get)
    assert k["ok"] is True and k["gecerli_borsa"] == 3
    assert k["sapma_pct"] is not None and k["sapma_pct"] > 0
    assert k["live_allowed"] is False and k["verdict"] == "NO-GO"


def test_analiz():
    a = ba.analiz()
    assert set(a["borsalar"]) == {"binance", "bybit", "okx", "kraken"}
    assert a["anahtar_gerekli"] is False and a["live_allowed"] is False
