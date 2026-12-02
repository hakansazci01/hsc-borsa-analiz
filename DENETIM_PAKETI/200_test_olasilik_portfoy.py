# -*- coding: utf-8 -*-
"""::DEV219 — Olasılık sıralamalı parçalı rotasyon; kağıt üstü, emir YOK."""
from __future__ import annotations

import random

import numpy as np

from ui import olasilik_portfoy as op
from ui import order_gate


def _momentum(n: int, base: float, phi: float) -> list[float]:
    rnd = random.Random(7)
    prices = [base]
    r = 0.0
    for _ in range(n - 1):
        r = phi * r + rnd.gauss(0, 0.004)
        prices.append(prices[-1] * (1 + r))
    return prices


def _series() -> dict[str, list[float]]:
    return {
        "A": _momentum(600, 100, 0.6),
        "B": _momentum(600, 100, -0.4),
        "C": _momentum(600, 100, 0.3),
    }


def test_probabilities_range_and_length():
    probs = op.probabilities(_series())
    assert set(probs) == {"A", "B", "C"}
    for arr in probs.values():
        assert len(arr) == 600
        assert float(arr.min()) >= 0.0 and float(arr.max()) <= 1.0
        assert float(arr.std()) > 0.0  # sinyal sabit 0.5 değil


def test_backtest_structure_and_cost_applied_once():
    s = _series()
    low = op.backtest(s, cost_pct=0.2)
    high = op.backtest(s, cost_pct=0.6)
    assert low["ran"] is True and low["trades"] > 0
    assert set(low) >= {"trades", "wins", "returns", "net_pct"}
    # Maliyet tur başına BİR kez: fark = işlem_sayısı * (0.6 - 0.2) puan.
    expected = low["trades"] * (0.6 - 0.2)
    diff = low["net_pct"] - high["net_pct"]
    assert abs(diff - expected) < 1e-4, (diff, expected)


def test_evaluate_never_goes():
    r = op.evaluate(_series(), cost_pct=0.6)
    assert r["ok"] is True and r["verdict"] == "NO-GO"
    assert r["go"] is False and r["live_allowed"] is False
    assert "dsr" in r and "pbo" in r


def test_refuses_when_real_orders_allowed(monkeypatch):
    monkeypatch.setattr(
        order_gate, "status",
        lambda: {"paper_only": False, "live_allowed": True})
    r = op.evaluate(_series())
    assert r["ran"] is False and r["verdict"] == "NO-GO"


def test_evaluate_accepts_user_risk_parameters():
    # ::DEV221 — arayüz risk ayarlarını evaluate'e geçirir; TypeError olmamalı.
    r = op.evaluate(_series(), cost_pct=0.6, top_k=3, slices=3,
                    entry_p=0.56)
    assert r["ran"] is True and r["verdict"] == "NO-GO"
    assert "dsr" in r and "pbo" in r


def test_insufficient_data_fails_closed():
    s = {"A": [100.0 + i for i in range(50)]}
    r = op.backtest(s, cost_pct=0.6)
    assert r["ran"] is False
    assert op.evaluate(s)["go"] is False
