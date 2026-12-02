"""Dinamik kayma testleri — senaryo, canlı YOK."""

from __future__ import annotations

from ui import dynamic_slippage as ds


def test_dynamic_slippage_factors():
    calm = ds.dynamic_slippage(10.0)
    crisis = ds.dynamic_slippage(10.0, vol_z=3.0, depth_multiplier=0.1,
                                 participation=0.3, queue_ahead=1.0)
    assert calm["ok"] is True and crisis["ok"] is True
    assert crisis["slippage_bps"] > calm["slippage_bps"] * 5
    assert crisis["multiple_of_static"] > calm["multiple_of_static"]
    assert ds.dynamic_slippage(10.0, depth_multiplier=0)["ok"] is False


def test_compare_and_audit():
    c = ds.compare_scenarios(60)
    assert c["ok"] is True and len(c["rows"]) == 4
    assert c["worst"]["name"] == "kriz"
    a = ds.audit(60)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["worst_net_bps"] < c["rows"][0]["static_net"]
    assert a["live_allowed"] is False
