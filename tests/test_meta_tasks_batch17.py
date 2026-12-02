"""Meta 17. parti — misafir/grafik/birleştirme/rozet/gezinme testleri."""

from __future__ import annotations

from ui import meta_tasks_batch17 as m


def test_g1_guest_access_read_only():
    g = m.guest_access()
    assert g["mode"] == "MISAFIR" and g["read_only"] is True
    assert g["can_write"] is False and g["orders"] == 0
    assert m.guest_access(guest=False)["ok"] is False
    assert m.guest_access("u", "p", guest=False)["mode"] == "KULLANICI"


def test_g2_hodl_chart_data():
    r = m.hodl_chart_data({"Grid NET": -0.216, "HODL": -18.162})
    assert r["points"] == 2 and r["correct_order"] is True
    assert m.hodl_chart_data({"A": 1})["ok"] is False
    assert m.hodl_chart_data(None)["ok"] is False


def test_g3_integration():
    assert m.integration_check(12, 27, True)["integrated"] is True
    assert m.integration_check(5, 27, True)["integrated"] is False
    assert m.integration_check(12, 27, False)["integrated"] is False


def test_g4_alert_badges():
    r = m.alert_badges(0.20, 0.15)
    assert r["alert"] is True and "FEE_YUKSEK" in r["badges"]
    assert "SPREAD_YUKSEK" in r["badges"]
    assert m.alert_badges(0.15, 0.10)["alert"] is False
    assert m.alert_badges(None, 0.1)["ok"] is False


def test_g5_navigation_proof():
    pages = [f"p{i}" for i in range(27)]
    assert m.navigation_proof(pages, pages)["all_ok"] is True
    r = m.navigation_proof(pages[:26], pages)
    assert r["all_ok"] is False and "p26" in r["missing"]
