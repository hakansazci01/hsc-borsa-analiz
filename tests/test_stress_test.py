"""Stres testi — ani çöküşte grid/sermaye, canlı YOK."""

from __future__ import annotations

import numpy as np

from ui import stress_test as st


def test_crash_path():
    c = list(np.linspace(100, 120, 100))
    r = st.crash_path(c, crash_pct=-0.20)
    assert r["ok"] is True and r["crash_at"] > 0
    assert r["close"][r["crash_at"]] < c[r["crash_at"]] * 0.85
    assert st.crash_path([1, 2, 3])["ok"] is False


def test_grid_stress_worse_than_normal():
    rng = np.random.default_rng(5)
    c = 100 + np.cumsum(rng.normal(0, 0.4, 120))
    h, l = c + 0.3, c - 0.3
    regs = ["yatay"] * 120
    normal = st.grid_stress(c, h, l, regs, crash_pct=-0.01)
    crash = st.grid_stress(c, h, l, regs, crash_pct=-0.30)
    assert normal["ok"] is True and crash["ok"] is True
    assert crash["max_drawdown"] <= normal["max_drawdown"]
    assert crash["live_allowed"] is False


def test_capital_stress():
    r = st.capital_stress(0.2, 0.55, 2.0, streak=8, n_trades=40)
    assert r["ok"] is True and r["stressed_ruin"] > r["base_ruin"]
    assert r["live_allowed"] is False
    assert st.capital_stress(None, 0.5, 1.0)["ok"] is False


def test_audit_never_go():
    rng = np.random.default_rng(7)
    c = 100 + np.cumsum(rng.normal(0, 0.3, 120))
    a = st.audit(c, c + 0.3, c - 0.3, ["yatay"] * 120, f=0.0, p=0.45, b=1.0)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
