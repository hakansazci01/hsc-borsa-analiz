"""Meta 18. parti — güvenlik/tasarım/kart/canlı veri/e2e testleri."""

from __future__ import annotations

from ui import meta_tasks_batch18 as m


def test_g1_guest_write_guard():
    r = m.guest_write_guard(["ayarlar", "hesabim", "bot", "piyasa"])
    assert r["blocked"] == 3 and r["secure"] is True
    assert m.guest_write_guard(["ayarlar"], read_only=False)["blocked"] == 0
    assert m.guest_write_guard(None)["ok"] is False


def test_g2_design_consistency():
    good = [{"name": "A", **m.DESIGN_TOKENS}, {"name": "B", **m.DESIGN_TOKENS}]
    assert m.design_consistency(good)["consistent"] is True
    bad = [{"name": "A", **m.DESIGN_TOKENS}, {"name": "B", "color": "#ff0000"}]
    assert m.design_consistency(bad)["consistent"] is False
    assert m.design_consistency(None)["ok"] is False


def test_g3_daily_report_card():
    r = m.daily_report_card(-0.216, -18.16, "net<=0")
    assert r["verdict"] == "NO-GO" and r["net_pct"] == -0.216
    assert m.daily_report_card(None, 1, "yok")["ok"] is False


def test_g4_hourly_refresh():
    assert m.hourly_refresh([1000, 4600, 8200])["refreshed"] is True
    assert m.hourly_refresh([1000, 5000])["refreshed"] is False
    assert m.hourly_refresh([1000])["ok"] is False


def test_g5_e2e_flow():
    r = m.e2e_flow(True, True, True, True)
    assert r["all_ok"] is True and r["live_opened"] is False
    assert m.e2e_flow(True, False, True, True)["all_ok"] is False
