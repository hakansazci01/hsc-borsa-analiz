"""Meta 25. parti — açıklama ve çalışıyor kanıt testleri."""

from __future__ import annotations

from ui import meta_tasks_batch25 as m


def test_g1_monitor_plugin():
    r = m.plugin_info("izleme", {"orders": 0, "fee": 0.15})
    assert r["works"] is True and "saatlik" in r["description"].lower()
    assert m.plugin_info("izleme", {})["works"] is False
    assert m.plugin_info("yok", 1)["ok"] is False


def test_g2_health_badge():
    r = m.health_badge_ok(4, True, True)
    assert r["badge"] == "YESIL" and r["correct"] is True
    assert m.health_badge_ok(2, True, True)["badge"] == "KIRMIZI"


def test_g3_log_viewer():
    assert m.log_viewer_ok(["a", "b"])["works"] is True
    assert m.log_viewer_ok([])["ok"] is False


def test_g4_visual_consistency():
    cards = [m.CARD_STYLE, m.CARD_STYLE]
    assert m.visual_consistency(cards)["consistent"] is True
    assert m.visual_consistency([m.CARD_STYLE, {}])["consistent"] is False


def test_g5_all_plugins():
    assert m.all_plugins({"izleme": True, "saglik": True, "log": True})["all_work"] is True
    assert m.all_plugins({"izleme": False})["all_work"] is False
