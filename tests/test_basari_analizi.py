# -*- coding: utf-8 -*-
"""::DEV211 — başarı analizi; gerçek emir YOK."""
from __future__ import annotations

from ui import basari_analizi as ba
from ui import order_gate


def test_analyze_returns_statistics_and_no_go():
    prices = [100 + i * 0.4 + (i % 9) * 0.3 for i in range(900)]
    r = ba.analyze(prices, bootstrap=300)
    assert r["ok"] is True and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False
    if r["ran"]:
        assert 0 <= r["win_rate"] <= 1
        assert 0 <= r["bootstrap_positive_prob"] <= 1
        assert r["max_drawdown_pct"] >= 0


def test_refuses_when_real_orders_allowed(monkeypatch):
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": False, "live_allowed": True})
    assert ba.analyze([100 + i for i in range(900)])["ran"] is False
