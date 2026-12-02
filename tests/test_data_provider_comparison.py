"""Veri sağlayıcı maliyet/fayda testleri — senaryo, canlı YOK."""

from __future__ import annotations

from ui import data_provider_comparison as dp


def test_decayed_edge():
    r = dp.decayed_edge(100, 7.0, 7.0)
    assert r["ok"] is True and abs(r["edge_after_latency"] - 50.0) < 1e-6
    z = dp.decayed_edge(100, 0.0, 7.0)
    assert z["edge_after_latency"] == 100.0
    assert dp.decayed_edge(None, 1)["ok"] is False


def test_cost_benefit_and_breakeven():
    c = dp.cost_benefit(100, free_latency_bars=7.0, paid_latency_bars=0.0,
                        trades_per_month=100, monthly_fee=100.0)
    assert c["ok"] is True and c["paid_edge_bps"] > c["free_edge_bps"]
    b = dp.breakeven_edge(free_latency_bars=7.0, paid_latency_bars=0.0,
                          trades_per_month=100, monthly_fee=100.0)
    assert b["ok"] is True and b["required_edge_bps"] > 0
    assert dp.breakeven_edge(free_latency_bars=0, paid_latency_bars=0)["ok"] is False


def test_audit_zero_edge_not_worth_it():
    a = dp.audit(0.0, free_latency_bars=1.0, paid_latency_bars=0.0,
                 trades_per_month=100, monthly_fee=500.0)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["gain"] < 0 and a["worth_it"] is False
    assert a["live_allowed"] is False
