"""Piyasa vs limit emir testleri — canlı YOK."""

from __future__ import annotations

from ui import execution_comparison as ec


def test_market_net():
    calm = ec.market_net(60, 0.0, 0.0)
    hot = ec.market_net(60, 2.0, -2.0, 0.3)
    assert calm["ok"] is True and hot["ok"] is True
    assert hot["net_bps"] < calm["net_bps"]
    assert calm["fill_probability"] == 1.0
    assert ec.market_net(None)["ok"] is False


def test_limit_net_probability_and_drift():
    deep = ec.limit_net(60, 20, 1.0, cancel_rate=1.0, horizon_bars=1.0)
    near = ec.limit_net(60, 1, 5.0, cancel_rate=0.0, horizon_bars=2.0)
    assert near["ok"] is True and deep["ok"] is True
    assert near["fill_probability"] > deep["fill_probability"]
    assert near["net_bps"] > 0
    assert near["adverse_drift_bps"] < 0
    assert ec.limit_net(60, None, 1.0)["ok"] is False


def test_compare_and_audit():
    c = ec.compare(60, 1, 5.0, cancel_rate=0.0, horizon_bars=2.0)
    assert c["ok"] is True and c["better"] in ("LIMIT", "PIYASA")
    assert c["edge_bps"] >= 0
    a = ec.audit(60, 1, 5.0, cancel_rate=0.0, horizon_bars=2.0)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
    # gross negatifse hangi tip olursa olsun NO-GO
    neg = ec.audit(-20, 0, 5.0)
    assert neg["verdict"] == "NO-GO"
