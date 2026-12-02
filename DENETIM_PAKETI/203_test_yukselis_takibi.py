# -*- coding: utf-8 -*-
"""::DEV220 — olasılıkla gir / yükselişte tut / düşüşte sat; emir YOK."""
from __future__ import annotations

import random

from ui import order_gate, yukselis_takibi as yt


def _momentum(n: int, base: float, phi: float, seed: int) -> list[float]:
    rnd = random.Random(seed)
    prices = [base]
    r = 0.0
    for _ in range(n - 1):
        r = phi * r + rnd.gauss(0, 0.004)
        prices.append(prices[-1] * (1 + r))
    return prices


def _series() -> dict[str, list[float]]:
    return {
        "A": _momentum(600, 100, 0.6, 7),
        "B": _momentum(600, 100, -0.4, 3),
        "C": _momentum(600, 100, 0.3, 11),
    }


def test_backtest_structure():
    r = yt.backtest(_series(), cost_pct=0.6)
    assert r["ran"] is True and r["trades"] > 0
    assert set(r) >= {"trades", "wins", "losses", "returns", "net_pct"}
    assert r["wins"] + r["losses"] == r["trades"]


def test_cost_applied_once_per_round_trip():
    s = _series()
    low = yt.backtest(s, cost_pct=0.2)
    high = yt.backtest(s, cost_pct=0.6)
    assert low["trades"] == high["trades"]
    expected = low["trades"] * (0.6 - 0.2)
    assert abs((low["net_pct"] - high["net_pct"]) - expected) < 1e-4


def test_patient_exit_trades_less_than_aggressive():
    s = _series()
    patient = yt.backtest(s, cost_pct=0.6)
    aggressive = yt.backtest(s, cost_pct=0.6, down_p=0.55, trail_atr=0.5)
    assert patient["trades"] < aggressive["trades"]


def test_evaluate_never_goes():
    r = yt.evaluate(_series(), cost_pct=0.6)
    assert r["ok"] is True and r["verdict"] == "NO-GO"
    assert r["go"] is False and r["live_allowed"] is False
    assert "dsr" in r and "pbo" in r


def test_refuses_when_real_orders_allowed(monkeypatch):
    monkeypatch.setattr(
        order_gate, "status",
        lambda: {"paper_only": False, "live_allowed": True})
    assert yt.evaluate(_series())["ran"] is False
    short = {"A": [100.0 + i for i in range(50)]}
    assert yt.evaluate(short)["go"] is False
