# -*- coding: utf-8 -*-
"""::DEV198 — rejim filtreli adaylar, gerçek emir YOK."""
from __future__ import annotations

import numpy as np

from ui import order_gate, regime_strategy as rs


def test_regime_and_volatility_are_bounded():
    prices = [100 + i * 0.5 + (i % 5) * 0.1 for i in range(100)]
    reg = rs.regime(prices)
    vol = rs.volatility(prices)
    assert len(reg) == len(prices) == len(vol)
    assert set(reg) <= {0, 1} and all(np.isfinite(v) for v in vol)


def test_backtest_and_evaluate_never_go():
    prices = [100 + i * 0.4 + np.sin(i / 4) for i in range(400)]
    b = rs.backtest(prices, cost_pct=0.6)
    assert b["ran"] is True and np.isfinite(b["net_pct"])
    r = rs.evaluate(prices, folds=6)
    assert r["ran"] is True and r["verdict"] == "NO-GO"
    assert r["go"] is False and r["live_allowed"] is False
    assert "dsr" in r and "pbo" in r


def test_evaluate_refuses_when_real_orders_allowed(monkeypatch):
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": False, "live_allowed": True})
    r = rs.evaluate([100 + i for i in range(200)])
    assert r["ran"] is False and r["live_allowed"] is False
