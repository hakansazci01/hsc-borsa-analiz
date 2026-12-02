"""Meta 29. parti — katalog/kanit/grafik/kilit testleri."""

from __future__ import annotations

from ui import meta_tasks_batch29 as m


def test_g1_catalog_display():
    r = m.catalog_display({"a": "Açıklama", "b": ""})
    assert r["shown"] == 1 and r["all_described"] is False
    assert m.catalog_display(None)["ok"] is False


def test_g2_evidence_panel():
    r = m.evidence_panel({"hodl": True, "fee": True})
    assert r["all_work"] is True and r["plugins"] == 2
    assert m.evidence_panel({"hodl": False})["all_work"] is False


def test_g3_chart_validation():
    good = {"hodl": (-0.216, -18.162), "fee": (0.10, 0.075)}
    assert m.chart_validation(good)["correct"] is True
    bad = {"hodl": (0, 0), "fee": (0.10, 0.075)}
    r = m.chart_validation(bad)
    assert r["correct"] is False and "hodl" in r["bad"]


def test_g4_zero_order_lock():
    r = m.zero_order_lock(0, False)
    assert r["locked"] is True and r["live_allowed"] is False
    assert m.zero_order_lock(1, False)["locked"] is False
    assert m.zero_order_lock(0, True)["locked"] is False


def test_g5_all():
    assert m.all_plugins({"katalog": True, "kanit": True, "grafik": True})["all_work"] is True
