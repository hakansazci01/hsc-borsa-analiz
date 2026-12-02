"""Likidite derinliği senaryo testleri — canlı YOK."""

from __future__ import annotations

from ui import liquidity_depth as ld


def test_depth_slippage_and_fill():
    deep = ld.depth_slippage(1.0, 10.0)
    thin = ld.depth_slippage(0.1, 10.0, 0.2)
    assert deep["ok"] is True and thin["ok"] is True
    assert thin["slippage_bps"] > deep["slippage_bps"]
    fd = ld.depth_fill_probability(1.0, 0.6)
    ft = ld.depth_fill_probability(0.1, 0.6)
    assert fd["fill_probability"] > ft["fill_probability"]
    assert ld.depth_slippage(0)["ok"] is False
    assert ld.depth_fill_probability(1.0, 2.0)["ok"] is False


def test_stress_and_audit():
    s = ld.depth_stress(60)
    assert s["ok"] is True and len(s["rows"]) == 4
    assert s["worst"]["depth"] == 0.1
    a = ld.audit(50)  # derinlik 0.1'de kayma 31.6 bp → net negatif
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["worst_net_bps"] < 0
    assert a["live_allowed"] is False
