# -*- coding: utf-8 -*-
"""::DEV196 — maliyet-farkındalıklı strateji, gerçek emir YOK."""
from __future__ import annotations

from ui import cost_aware_strategy as cas
from ui import order_gate


def test_signals_and_backtest_are_finite():
    prices = [100 + i * 0.5 for i in range(80)]
    trend = cas.trend_signal(prices)
    meanrev = cas.meanrev_signal(prices)
    assert len(trend) == len(prices) and len(meanrev) == len(prices)
    import math
    assert all(math.isfinite(x) for x in trend)
    r = cas.backtest(prices, trend, cost_pct=0.6)
    assert r["ran"] is True and math.isfinite(r["net_pct"])
    assert r["trades"] >= 0


def test_evaluate_is_no_go_and_has_statistics():
    prices = [100 + i * 0.4 + (i % 7) * 0.2 for i in range(300)]
    r = cas.evaluate(prices, cost_pct=0.6, folds=6)
    assert r["ran"] is True and r["verdict"] == "NO-GO"
    assert r["go"] is False and r["live_allowed"] is False
    assert "trend" in r["candidates"] and "meanrev" in r["candidates"]
    assert "dsr" in r and "pbo" in r


def test_no_evaluation_when_real_orders_allowed(monkeypatch):
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": False, "live_allowed": True})
    r = cas.evaluate([100 + i for i in range(100)])
    assert r["ran"] is False and r["live_allowed"] is False
