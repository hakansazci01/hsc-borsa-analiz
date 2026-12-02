"""Yeni yön: trend-following maliyetli test (canlı YOK, brüt YOK)."""

from __future__ import annotations

import numpy as np

from ui import trend_edge_test as t


def test_ema_basic():
    arr = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    e = t.ema(arr, 3)
    assert len(e) == 5 and e[0] == 1.0 and e[-1] > e[0]


def test_trend_backtest_insufficient():
    assert t.trend_backtest([1, 2, 3])["ok"] is False


def test_trend_backtest_cost_applied():
    arr = [100 + i * 0.5 + 3 * np.sin(i / 4) for i in range(200)]
    r = t.trend_backtest(arr, fast=10, slow=30)
    assert r["ok"] is True and r["cost_pct"] > 0
    assert r["verdict"] in ("NO-GO", "GO-ADAYI") and r["live_allowed"] is False


def test_compare_with_hodl():
    r = {"net_pct": -1.0}
    c = t.compare_with_hodl(r, -18.0)
    assert c["excess_pct"] == 17.0 and c["verdict"] == "NO-GO"  # net<0
    assert t.compare_with_hodl(r, None)["ok"] is False
