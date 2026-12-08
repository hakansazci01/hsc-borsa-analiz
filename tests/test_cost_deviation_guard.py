"""Meta GÖREV3 — maliyet sapması otomatik DURAKLAT testleri (live YOK)."""

from __future__ import annotations

from ui import cost_deviation_guard as cdg
from ui import grid_state_machine as gsm


def test_within_tolerance_is_run():
    r = cdg.check(0.7)
    assert r["action"] == cdg.RUN and r["deviation_pct"] == 0.1
    assert r["live_allowed"] is False


def test_above_tolerance_is_pause():
    r = cdg.check(0.85)
    assert r["action"] == cdg.PAUSE
    assert r["deviation_pct"] == 0.25
    assert "cost:sapma>0.2" in r["reason"]


def test_exactly_tolerance_is_run():
    assert cdg.check(0.8)["action"] == cdg.RUN


def test_missing_or_invalid_is_fail_closed():
    for value in (None, "x", -1, float("nan")):
        assert cdg.check(value)["action"] == cdg.PAUSE


def test_state_machine_integrates_cost_guard():
    s = gsm.new_state()
    good = gsm.evaluate(s, balance_try=506.0, peak_balance_try=506.0,
                        adx_4h=18.0, data_age_min=15.0, in_band=True,
                        realized_cost_pct=0.65)
    assert good["state"] == gsm.PAUSE  # gölge net yok, ama maliyet hatası da yok
    assert not any("maliyet" in r for r in good["reasons"])
    bad = gsm.evaluate(s, balance_try=506.0, peak_balance_try=506.0,
                       adx_4h=18.0, data_age_min=15.0, in_band=True,
                       realized_cost_pct=0.95)
    assert any("maliyet_sapmasi" in r for r in bad["reasons"])
