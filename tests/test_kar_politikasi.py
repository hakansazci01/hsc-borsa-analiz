# -*- coding: utf-8 -*-
"""::DEV210 — hesap bazlı kâr politikası; gerçek emir YOK."""
from __future__ import annotations

from ui import kar_politikasi as kp


def test_no_trade_without_positive_expectancy():
    r = kp.run(capital_try=24.4, bnb_try_value=852.4, target_try=885.0,
               cost_pct=0.6, net_expectancy_pct=0.00157, observed_trades=111)
    assert r["decision"] == "HOLD"
    assert r["verdict"] == "NO-GO" and r["live_allowed"] is False
    assert r["trades_needed"] > r["observed_trades"]


def test_trade_allowed_only_with_verified_edge():
    r = kp.run(capital_try=100.0, bnb_try_value=0.0, target_try=103.0,
               cost_pct=0.6, net_expectancy_pct=3.0, observed_trades=100)
    assert r["decision"] == "OPEN"  # 3% > 1.8% eşik, 2 işlem yeterli
    assert r["verdict"] == "NO-GO" and r["live_allowed"] is False
