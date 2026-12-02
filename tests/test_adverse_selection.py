"""Adverse selection / negative drift testleri — araştırma kaynaklı (canlı YOK)."""

from __future__ import annotations

from ui import adverse_selection as a


def test_fill_probability():
    r = a.fill_probability(0.1, 0.9)
    assert r["ok"] is True and 0 <= r["probability"] <= 1
    assert a.fill_probability(None, 0.5)["ok"] is False


def test_negative_drift():
    r = a.negative_drift(100)
    assert r["total_bps"] == -80.0 and r["total_pct"] == -0.8
    assert r["live_allowed"] is False


def test_maker_edge_negative():
    r = a.maker_edge(0.9)
    assert r["edge_bps"] < 0 or r["positive"] is False  # 0.9*(0.5-0.8)=-0.27
    assert a.maker_edge(None)["ok"] is False


def test_corrected_grid_net():
    r = a.corrected_grid_net(-0.216, 54)
    assert r["adverse_drag_pct"] < 0
    assert r["corrected_net_pct"] < -0.216
    assert r["verdict"] == "NO-GO" and r["live_allowed"] is False
