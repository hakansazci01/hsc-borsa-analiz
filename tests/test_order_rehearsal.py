"""Emir provası — gerçek filtrelerle doğrular, asla göndermez."""

from __future__ import annotations

from ui import order_rehearsal as orr


def _filtreler(sym):
    return {"min_qty": 0.000001, "step": 0.000001, "tick": 0.01,
            "min_notional": 10.0}


def test_gecerli_emir_govdesi():
    r = orr.rehearse("BTC_TRY", "BUY", 100.0,
                     price_getter=lambda s: 100000.0,
                     filters_getter=_filtreler,
                     balance_getter=lambda: 265.0)
    assert r["hazir"] is True
    assert r["quantity"] == 0.001
    assert r["actual_notional_try"] == 100.0
    assert r["sent"] is False and r["live_allowed"] is False
    assert r["verdict"] == "NO-GO"


def test_maker_post_only_fiyati_ve_tipi():
    r = orr.rehearse("BTC_TRY", "BUY", 100.0, post_only=True,
                     price_getter=lambda s: 100000.0,
                     filters_getter=_filtreler,
                     balance_getter=lambda: 265.0)
    assert r["post_only"] is True and r["order_type"] == 7
    assert r["maker_price"] == 99999.99  # en iyi alışın bir tick altı
    assert r["sent"] is False and r["live_allowed"] is False
    sat = orr.rehearse("BTC_TRY", "SELL", 100.0, post_only=True,
                       price_getter=lambda s: 100000.0,
                       filters_getter=_filtreler,
                       balance_getter=lambda: 265.0)
    assert sat["maker_price"] == 100000.01


def test_minnotional_ve_bakiye_red():
    kucuk = orr.rehearse("BTC_TRY", "BUY", 5.0,
                         price_getter=lambda s: 100000.0,
                         filters_getter=_filtreler,
                         balance_getter=lambda: 265.0)
    assert kucuk["hazir"] is False
    assert any("minNotional" in n for n in kucuk["nedenler"])
    yetersiz = orr.rehearse("BTC_TRY", "BUY", 1000.0,
                            price_getter=lambda s: 100000.0,
                            filters_getter=_filtreler,
                            balance_getter=lambda: 265.0)
    assert yetersiz["hazir"] is False
    assert any("bakiye" in n for n in yetersiz["nedenler"])


def test_fiyat_yoksa_fail_closed():
    r = orr.rehearse("BTC_TRY", "BUY", 100.0,
                     price_getter=lambda s: 0,
                     filters_getter=_filtreler,
                     balance_getter=lambda: 265.0)
    assert r["hazir"] is False
    assert any("fiyat" in n for n in r["nedenler"])
    assert r["sent"] is False


def test_gecerli_taraf_sadece_buy_sell():
    r = orr.rehearse("BTC_TRY", "HOLD", 100.0,
                     price_getter=lambda s: 100000.0,
                     filters_getter=_filtreler,
                     balance_getter=lambda: 265.0)
    assert r["hazir"] is False
    assert any("taraf" in n for n in r["nedenler"])
