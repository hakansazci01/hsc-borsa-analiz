"""Finansal analiz derinliği testleri — ölçüm yapar, edge/canlı izni vermez."""

from __future__ import annotations

from ui import financial_analytics as fa


def test_ulcer_index_detects_depth_and_duration():
    shallow = [0.0, -1.0, 0.0, -1.0, 0.0]
    deep = [0.0, -20.0, -20.0, -20.0, 0.0]
    assert fa.ulcer_index(returns=deep) > fa.ulcer_index(returns=shallow)
    assert fa.ulcer_index(returns=[]) is None


def test_drawdown_profile():
    eq = [100, 110, 88, 95, 112]
    p = fa.drawdown_profile(equity=eq)
    assert p["max_drawdown_pct"] == -20.0
    assert p["longest_underwater_bars"] == 2
    assert p["currently_underwater"] is False
    assert p["live_allowed"] is False
    assert fa.drawdown_profile(equity=[1])["reliable"] is False


def test_expectancy_ci_with_and_without_cost():
    returns = [1.0] * 50
    raw = fa.expectancy_ci(returns)
    net = fa.expectancy_ci(returns, cost_pct=0.6)
    assert raw["mean_pct"] == 1.0
    assert net["mean_pct"] == 0.4
    assert net["positive_with_confidence"] is True
    assert fa.expectancy_ci([1, 2])["reliable"] is False


def test_expectancy_ci_can_be_negative_with_confidence():
    out = fa.expectancy_ci([-1.0] * 50)
    assert out["positive_with_confidence"] is False
    assert out["high_pct"] < 0


def test_variance_drag_and_cost_breakeven():
    d = fa.variance_drag(1.0, 2.0)
    assert d["variance_drag_pct"] == 2.0
    assert d["approx_geometric_pct"] == -1.0
    c = fa.cost_breakeven(0.5, 0.6)
    assert c["beats_cost"] is False
    assert c["live_allowed"] is False
    c2 = fa.cost_breakeven(1.5, 0.6)
    assert c2["beats_cost"] is True


def test_report_never_claims_edge():
    r = fa.report([1.0, -0.5] * 20, cost_pct=0.6)
    assert r["edge_claim"] is False
    assert r["live_allowed"] is False
    assert "equity" in r and "expectancy" in r and "growth" in r and "cost" in r
