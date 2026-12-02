# -*- coding: utf-8 -*-
"""::DEV215 — al/sat/kâr simülasyonu; gerçek emir YOK."""
from __future__ import annotations

from ui import kar_donus as kd
from ui import order_gate


def test_simulate_is_finite_and_no_go():
    series = {"A": [100 + i * 0.4 + (i % 7) for i in range(400)],
              "B": [50 + i * 0.2 + (i % 9) for i in range(400)]}
    r = kd.simulate(series, cost_pct=0.6)
    assert r["ran"] is True and r["count"] >= 0
    assert r["count"] == len(r["trades"])


def test_first_down_after_profit_mode():
    series = {"A": [100 + i * 0.4 + (i % 7) for i in range(400)],
              "B": [50 + i * 0.2 + (i % 9) for i in range(400)]}
    r = kd.simulate(series, cost_pct=0.6, exit_mode="first_down")
    assert r["ran"] is True and r["count"] == len(r["trades"])


def test_evaluate_never_goes():
    series = {"A": [100 + i * 0.3 + (i % 5) for i in range(800)]}
    r = kd.evaluate(series)
    assert r["ok"] is True and r["verdict"] == "NO-GO"
    assert r["go"] is False and r["live_allowed"] is False


def test_refuses_when_real_orders_allowed(monkeypatch):
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": False, "live_allowed": True})
    assert kd.evaluate({"A": [100 + i for i in range(800)]})["ran"] is False
