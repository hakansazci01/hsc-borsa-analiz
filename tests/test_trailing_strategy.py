# -*- coding: utf-8 -*-
"""::DEV206 — ATR izleyen stop adayı, gerçek emir YOK."""
from __future__ import annotations

from ui import order_gate, trailing_strategy as ts


def test_atr_and_backtest_are_finite():
    prices = [100 + i * 0.4 + (i % 6) * 0.2 for i in range(300)]
    atr = ts.atr_pct(prices)
    assert len(atr) == len(prices) and all(a >= 0 for a in atr)
    r = ts.backtest(prices, cost_pct=0.6)
    assert r["ran"] is True and r["trades"] >= 0


def test_evaluate_is_no_go():
    prices = [100 + i * 0.3 + (i % 5) for i in range(600)]
    r = ts.evaluate(prices, folds=8)
    assert r["ran"] is True and r["verdict"] == "NO-GO"
    assert r["go"] is False and r["live_allowed"] is False
    assert "dsr" in r and "pbo" in r


def test_refuses_when_real_orders_allowed(monkeypatch):
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": False, "live_allowed": True})
    assert ts.evaluate([100 + i for i in range(300)])["ran"] is False
