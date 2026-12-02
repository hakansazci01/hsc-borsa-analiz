# -*- coding: utf-8 -*-
"""::DEV — Binance TR gerçek emir defteri kotasyonu ve fiyat kaynak zinciri."""
from __future__ import annotations

import pytest

from ui import tr_book, tr_scalper


def _book(bid="4.134", ask="4.139"):
    return (True, {"code": 0, "data": {
        "lastUpdateId": 1,
        "bids": [[bid, "100"], [str(float(bid) - 0.01), "200"]],
        "asks": [[ask, "150"], [str(float(ask) + 0.01), "250"]],
    }})


def test_norm_symbol_bicimleri():
    assert tr_book.norm_symbol("HEI_TRY") == "HEI_TRY"
    assert tr_book.norm_symbol("HEITRY") == "HEI_TRY"
    assert tr_book.norm_symbol("btc-try") == "BTC_TRY"
    assert tr_book.norm_symbol("1000CATTRY") == "1000CAT_TRY"
    assert tr_book.norm_symbol("XRP/USDT") == "XRP_USDT"


def test_quote_gercek_defter_cozumu():
    q = tr_book.quote("HEI_TRY", fetch=lambda *a, **k: _book(), ttl=0)
    assert q["ok"] is True
    assert q["bid"] == pytest.approx(4.134)
    assert q["ask"] == pytest.approx(4.139)
    assert q["mid"] == pytest.approx((4.134 + 4.139) / 2)
    assert q["spread_bps"] == pytest.approx((4.139 / 4.134 - 1) * 10000)


def test_quote_alt_cizgisiz_sembol_duzeltilir():
    seen = {}

    def fake(path, params=None, **kw):
        seen["path"] = path
        seen["symbol"] = (params or {}).get("symbol")
        return _book()

    tr_book.quote("HEITRY", fetch=fake, ttl=0)
    assert seen["path"] == "/open/v1/market/depth"
    assert seen["symbol"] == "HEI_TRY"


def test_quote_bos_defter_fail_closed():
    q = tr_book.quote("HEI_TRY", fetch=lambda *a, **k: (True, {"data": {}}), ttl=0)
    assert q["ok"] is False and "boş" in q["reason"]
    assert tr_book.bid("HEI_TRY", fetch=lambda *a, **k: (True, {"data": {}})) is None


def test_quote_hata_durumunda_ok_false():
    q = tr_book.quote("HEI_TRY", fetch=lambda *a, **k: (False, {"code": 2802}), ttl=0)
    assert q["ok"] is False
    assert tr_book.ask("HEI_TRY", fetch=lambda *a, **k: (False, {"code": 2802})) is None


def test_canli_fiyat_kaynagi_emir_defteri_once():
    """tr_scalper.price önce gerçek TR defterini kullanmalı (BTCTurk değil).

    Test paketinde `tr_scalper.price` çevrimdışı sahte ile 100.0'a sabitlenir;
    bu yüzden önceliği doğrudan kaynak dosyadan doğruluyoruz.
    """
    from pathlib import Path

    src = (Path(__file__).resolve().parent.parent / "ui" / "tr_scalper.py").read_text(encoding="utf-8")
    fn = src[src.index("def price("):src.index("def klines(")]
    assert "tr_book" in fn and "tr_book.mid(" in fn
    # Emir defteri, BTCTurk/klines yedeğinden ÖNCE gelmeli.
    assert fn.index("tr_book.mid(") < fn.index("klines(")


def test_net_profit_engine_dogru_endpoint_ve_sembol(monkeypatch):
    from ui import net_profit_engine as npe

    calls = []

    def fake(path, params=None, **kw):
        calls.append((path, (params or {}).get("symbol")))
        return _book("101.2", "101.4")

    monkeypatch.setattr(npe.t, "_request", fake)
    bid, src = npe.observed_exit_quote("HEI_TRY")
    assert bid == pytest.approx(101.2) and src == "orderbook_bid"
    assert calls[0] == ("/open/v1/market/depth", "HEI_TRY")


def test_usdtry_canli_kur_oncesi(monkeypatch):
    from ui import bnb_public_data as bd

    bd._FX_CACHE.clear()

    def fake_get(url, timeout=20):
        if "USDTTRY" in url:
            return {"price": "50.71"}
        raise AssertionError("canlı kur varken günlük kaynağa düşmemeli")

    monkeypatch.setattr(bd, "_get", fake_get)
    assert bd.usdtry() == pytest.approx(50.71)


def test_usdtry_yedek_zincir(monkeypatch):
    from ui import bnb_public_data as bd

    bd._FX_CACHE.clear()

    def fake_get(url, timeout=20):
        if "USDTTRY" in url:
            raise OSError("canlı kaynak yok")
        if "frankfurter" in url:
            return {"rates": {"TRY": 50.812}}
        raise AssertionError("beklenmeyen url")

    monkeypatch.setattr(bd, "_get", fake_get)
    assert bd.usdtry() == pytest.approx(50.812)


def test_usdtry_hepsi_olusse_none(monkeypatch):
    from ui import bnb_public_data as bd

    bd._FX_CACHE.clear()
    monkeypatch.setattr(bd, "_get", lambda *a, **k: (_ for _ in ()).throw(OSError("yok")))
    assert bd.usdtry() is None


def test_usdtry_enjeksiyon_gunluk_kaynak():
    """Enjekte fetch eski davranışı korur (ağa çıkmaz)."""
    from ui import bnb_public_data as bd

    assert bd.usdtry(lambda url: {"rates": {"TRY": 50.0}}) == pytest.approx(50.0)
