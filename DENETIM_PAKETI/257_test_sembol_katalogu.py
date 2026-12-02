# -*- coding: utf-8 -*-
"""::DEV241 — tüm coin kataloğu ve güncel fiyat (gerçek veri)."""
from __future__ import annotations

from ui import sembol_katalogu as sk


def _fetch(url):
    return {"symbols": [
        {"symbol": "BTCUSDT", "status": "TRADING", "quoteAsset": "USDT",
         "baseAsset": "BTC"},
        {"symbol": "PEPEUSDT", "status": "TRADING", "quoteAsset": "USDT",
         "baseAsset": "PEPE"},
        {"symbol": "ABCUPUSDT", "status": "TRADING", "quoteAsset": "USDT",
         "baseAsset": "ABCUP"},
        {"symbol": "XRPBTC", "status": "TRADING", "quoteAsset": "BTC",
         "baseAsset": "XRP"},
        {"symbol": "OLDUSDT", "status": "BREAK", "quoteAsset": "USDT",
         "baseAsset": "OLD"},
    ]}


def test_catalog_all_tr_and_global(monkeypatch):
    sk._CACHE.clear()
    symbols = sk.semboller(_fetch)
    for s in ("BTC_TRY", "ETH_TRY", "BNB_TRY", "ADA_TRY", "GALA_TRY"):
        assert s in symbols
    assert "PEPE_TRY" in symbols
    assert "ABCUP_TRY" not in symbols  # kaldıraçlı ürünler dışarıda
    assert "OLD_TRY" not in symbols     # işlem görmeyen
    assert symbols == sorted(set(symbols))


def test_fresh_price_and_cache(monkeypatch):
    sk._CACHE.clear()
    monkeypatch.setattr(sk.bnb_public_data, "usdtry", lambda: 50.0)
    calls = []

    def fake(symbol, interval="1h", total=1000):
        calls.append((symbol, interval))
        return [[0, 0, 0, 0, "100", 1], [0, 0, 0, 0, "101", 1]]

    monkeypatch.setattr(sk.public_klines, "fetch", fake)
    r1 = sk.guncel_fiyat("BTC_TRY")
    r2 = sk.guncel_fiyat("BTC_TRY")
    assert r1["ok"] is True and r1["fiyat"] == 5050.0 and r1["ts"] > 0
    assert r2 == r1 and len(calls) == 1  # 60 sn önbellek
    seri = sk.fiyat_serisi("BTC_TRY", interval="1h", total=400)
    assert seri == [5000.0, 5050.0]


def test_page_uses_catalog():
    page = (sk.ROOT / "app_pages" / "kurallarim.py").read_text(encoding="utf-8")
    assert "sembol_katalogu" in page and "_katalog = sk.semboller()" in page
