"""Sermaye koruma testleri — edge yoksa boyut yok, canlı YOK."""

from __future__ import annotations

from ui import capital_preservation as cp


def test_kelly_fraction():
    k = cp.kelly_fraction(0.55, 2.0)
    assert k["ok"] is True and abs(k["kelly"] - 0.325) < 1e-9
    neg = cp.kelly_fraction(0.30, 2.0)
    assert neg["kelly"] < 0
    assert cp.kelly_fraction(None, 2.0)["ok"] is False
    assert cp.kelly_fraction(0.5, 0) ["ok"] is False


def test_fractional_and_drawdown_cap():
    h = cp.fractional_kelly(0.2, 0.5)
    assert h["size"] == 0.1
    q = cp.fractional_kelly(0.2, 0.25)
    assert q["size"] == 0.05
    cap = cp.drawdown_cap(0.60, max_drawdown=0.20, horizon_days=90)
    assert cap["ok"] is True and 0 < cap["drawdown_cap"] < 1
    assert cp.drawdown_cap(0)["ok"] is False
    assert cp.drawdown_cap(0.6, max_drawdown=1.0)["ok"] is False


def test_ruin_probability():
    safe = cp.ruin_probability(0.0, 0.5, 2.0, n_trades=50)
    risky = cp.ruin_probability(0.5, 0.5, 2.0, n_trades=50)
    assert safe["ok"] is True and safe["ruin_probability"] == 0.0
    assert risky["ruin_probability"] > safe["ruin_probability"]
    assert risky["live_allowed"] is False


def test_sizing_and_audit_no_edge():
    s = cp.sizing(0.45, 1.0, 0.60, 506.0)  # p*b-q < 0
    assert s["ok"] is True and s["no_trade"] is True and s["amount"] == 0.0
    a = cp.audit(0.45, 1.0, 0.60, 506.0)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False


def test_sizing_with_positive_edge():
    s = cp.sizing(0.55, 2.0, 0.60, 506.0)
    assert s["ok"] is True and s["kelly"] > 0
    assert 0 < s["amount"] <= 506.0
    assert s["recommended_fraction"] <= s["half_kelly"] + 1e-9
    assert s["recommended_fraction"] <= s["drawdown_cap"] + 1e-9
