"""Kapasite / piyasa etkisi testleri — araştırma kaynaklı (canlı YOK)."""

from __future__ import annotations

from ui import capacity_impact as c


def test_square_root_impact():
    r = c.square_root_impact(506, 100_000_000, 3.0)
    assert r["ok"] is True and r["impact_bps"] < 1.0
    assert c.square_root_impact(-1, 100, 3)["ok"] is False


def test_capacity_limit():
    r = c.capacity_limit(30, 2.0, Y=1.0)  # araştırmadaki örnek Y=1.0
    assert r["ok"] is True and abs(r["max_participation"] - 0.0225) < 1e-6
    assert c.capacity_limit(0, 2.0)["ok"] is False


def test_small_capital_check():
    r = c.small_capital_check(506, 100_000_000, 3.0)
    assert r["negligible"] is True and "edge" in r["conclusion"]
    assert r["live_allowed"] is False
