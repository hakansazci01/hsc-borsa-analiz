"""BORSA-TARAFI KORUYUCU EMİR (P0) — yalnızca plan + doğrulama; emir yok."""
from __future__ import annotations

from ui import exchange_protective as ep


def test_plan_long_stop_ve_tp():
    p = ep.plan("BTC_TRY", "BUY", 1.5, entry_price=100.0, stop_price=95.0,
                take_profit=110.0)
    assert p["ok"] is True
    assert p["sent"] is False and p["go"] is False and p["live_allowed"] is False
    bacaklar = {x["type"]: x for x in p["legs"]}
    assert bacaklar["STOP_LOSS"]["trigger"] == 95.0
    assert bacaklar["STOP_LOSS"]["side"] == "SELL"
    assert bacaklar["TAKE_PROFIT"]["trigger"] == 110.0


def test_plan_yon_kontrolleri():
    assert ep.plan("BTC_TRY", "BUY", 1, 100, 105)["ok"] is False   # long stop üstte olamaz
    assert ep.plan("BTC_TRY", "SELL", 1, 100, 95)["ok"] is False   # short stop altta olamaz
    assert ep.plan("BTC_TRY", "SELL", 1, 100, 105)["ok"] is True
    assert ep.plan("BTC_TRY", "BUY", 0, 100, 95)["ok"] is False
    assert ep.plan("BTC_TRY", "BUY", 1, 100, 95, take_profit=0)["ok"] is False
    assert ep.plan("BTC_TRY", "HOLD", 1, 100, 95)["ok"] is False


def test_verify_on_exchange_fail_closed():
    assert ep.verify_on_exchange([], {"1"})["ok"] is False
    r = ep.verify_on_exchange(["1", "2"], {"1"})
    assert r["ok"] is False and r["missing"] == ["2"]
    ok = ep.verify_on_exchange(["1"], {"1", "9"})
    assert ok["ok"] is True and ok["go"] is False and ok["live_allowed"] is False
