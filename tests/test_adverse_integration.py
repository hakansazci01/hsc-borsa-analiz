"""Adverse entegrasyon testleri — canlı YOK."""

from __future__ import annotations

from ui import adverse_integration as a


def test_g1_apply_backtests():
    out = a.apply_to_backtests([{"net_pct": -0.216, "fills": 54}])
    assert out["all_no_go"] is True
    assert out["corrected"][0]["corrected_net_pct"] < -0.216


def test_g2_panel():
    out = a.maker_edge_panel(True)
    assert out["visible"] is True and out["edge_bps"] < 0


def test_g3_guide():
    assert a.guide_with_adverse("eski kılavuz")["updated"] is True


def test_g4_auto_update():
    assert a.auto_update_adverse(True, -0.8, -0.7)["updated"] is True
    assert a.auto_update_adverse(False, -0.8, -0.7)["updated"] is False


def test_g5_full():
    out = a.full_checks({"backtest": True, "panel": True, "kilavuz": True, "veri": True})
    assert out["all_ok"] is True and out["verdict"] == "NO-GO"
