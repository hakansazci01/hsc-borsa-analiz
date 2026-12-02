# -*- coding: utf-8 -*-
"""::DEV214 — maliyet farkındalıklı tahmin filtresi; emir YOK."""
from __future__ import annotations

from ui import ml_filtre as ml
from ui import order_gate


def test_features_and_backtest_are_finite():
    prices = [100 + i * 0.4 + (i % 7) * 0.2 for i in range(500)]
    x = ml.features(prices)
    assert x.shape[0] == len(prices)
    r = ml.backtest(prices, cost_pct=0.6)
    assert r["ran"] is True and r["trades"] >= 0


def test_evaluate_never_goes():
    prices = [100 + i * 0.3 + (i % 5) for i in range(900)]
    r = ml.evaluate(prices, folds=5)
    assert r["ok"] is True and r["verdict"] == "NO-GO"
    assert r["go"] is False and r["live_allowed"] is False


def test_refuses_when_real_orders_allowed(monkeypatch):
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": False, "live_allowed": True})
    assert ml.evaluate([100 + i for i in range(900)])["ran"] is False
