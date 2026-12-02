"""Parametre duyarlılığı sweep testleri — canlı YOK."""

from __future__ import annotations

import numpy as np

from ui import parameter_sensitivity as ps


def test_sweep_grid():
    rng = np.random.default_rng(8)
    c = 100 + np.cumsum(rng.normal(0, 0.4, 160))
    h, l = c + 0.3, c - 0.3
    regs = ["yatay"] * 160
    s = ps.sweep_grid(c, h, l, regs, spacings=(0.01, 0.03), level_counts=(2, 3))
    assert s["ok"] is True and s["n_combos"] == 4
    assert s["best"]["pnl"] >= s["worst"]["pnl"]
    assert s["live_allowed"] is False
    assert ps.sweep_grid(c, h, l, regs, spacings=(), level_counts=())["ok"] is False


def test_stability():
    rows = [{"pnl": -1}, {"pnl": -2}, {"pnl": -3}]
    s = ps.stability(rows)
    assert s["stable_negative"] is True and s["sign_flips"] == 0
    mixed = ps.stability([{"pnl": 1}, {"pnl": -2}])
    assert mixed["stable_negative"] is False and mixed["sign_flips"] == 1
    assert ps.stability([])["ok"] is False


def test_audit_never_go():
    rng = np.random.default_rng(3)
    c = 100 + np.cumsum(rng.normal(0, 0.3, 140))
    a = ps.audit(c, c + 0.3, c - 0.3, ["yatay"] * 140)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
