"""Fırsat maliyeti / HODL karşılaştırması testleri — yanıltıcı kârı engeller."""

from __future__ import annotations

import pandas as pd
import pytest

from ui import opportunity_cost as oc


def test_hodl_return_basic_and_fail_closed():
    assert oc.hodl_return_pct([100, 110, 121]) == 21.0
    assert oc.hodl_return_pct([100, 90]) == -10.0
    assert oc.hodl_return_pct([100]) is None
    assert oc.hodl_return_pct([0, 100]) is None
    assert oc.hodl_return_pct(["x", 100]) is None


def test_strategy_below_hodl_is_no_go():
    prices = [100, 110, 121]  # HODL +%21
    out = oc.compare(0.3, prices, costs_applied=True)
    assert out["beats_hodl"] is False
    assert out["verdict"] == "NO-GO"
    assert "HODL yenilemedi" in out["reasons"]
    assert out["live_allowed"] is False


def test_strategy_above_hodl_and_costs_is_candidate():
    prices = [100, 101, 102]  # HODL +%2
    out = oc.compare(3.5, prices, costs_applied=True)
    assert out["beats_hodl"] is True
    assert out["verdict"] == "GO-ADAYI"
    assert out["excess_vs_hodl_pct"] == pytest.approx(1.5)


def test_gross_profit_never_accepted_without_costs():
    prices = [100, 100, 100]
    out = oc.compare(5.0, prices, costs_applied=False)
    assert out["verdict"] == "NO-GO"
    assert "maliyetler uygulanmadi" in out["reasons"]


def test_cash_and_fx_benchmarks():
    prices = [100, 101]
    out = oc.compare(2.0, prices, cash_pct=3.0, costs_applied=True)
    assert out["verdict"] == "NO-GO"
    assert "nakit/USD yenilemedi" in out["reasons"]
    out2 = oc.compare(5.0, prices, cash_pct=3.0, fx_prices=[100, 105],
                      costs_applied=True)
    assert out2["fx_pct"] == 5.0


def test_from_frame_and_missing_data():
    frame = pd.DataFrame({"Close": [100, 105, 110]})
    out = oc.from_frame(8.0, frame, costs_applied=True)
    assert out["hodl_pct"] == 10.0
    assert oc.from_frame(1.0, None)["verdict"] == "NO-GO"
    assert oc.from_frame(1.0, pd.DataFrame({"X": [1]}))["verdict"] == "NO-GO"
