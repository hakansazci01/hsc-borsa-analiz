"""Meta 15. parti — izleme döngüsü testleri (emir YOK, canlı YOK)."""

from __future__ import annotations

from ui import monitor_loop as m


def test_g1_hourly_sample_writes_no_orders():
    r = m.hourly_sample(0.15, 0.10, now=1000)
    assert r["ok"] is True and r["record"]["orders"] == 0
    assert r["record"]["live_allowed"] is False
    assert m.hourly_sample(None, 0.1)["ok"] is False


def test_g2_daily_net_vs_hodl():
    r = m.daily_net_vs_hodl(-0.216, -18.16)
    assert r["beats_hodl"] is True and r["absolute_profit"] is False
    assert r["excess_pct"] == 17.944
    assert m.daily_net_vs_hodl(None, 1)["ok"] is False


def test_g3_official_fee_change():
    assert m.official_fee_change(0.10, 0.10)["changed"] is False
    down = m.official_fee_change(0.10, 0.075)
    assert down["alert"] is True and down["lower"] is True
    assert "dustu" in down["reason"]
    assert m.official_fee_change(0.10, None)["alert"] is True


def test_g4_all_conditions_alert_no_live():
    r = m.all_conditions_alert([True] * 7)
    assert r["all_met"] is True and r["alert"] is True
    assert r["live_opened"] is False and r["live_allowed"] is False
    assert m.all_conditions_alert([True, False])["all_met"] is False


def test_g5_paper_lock():
    r = m.paper_lock(5, 0)
    assert r["verified"] is True and r["orders_sent"] == 0
    assert m.paper_lock(5, 1)["verified"] is False
    assert m.paper_lock(None, 0)["ok"] is False
