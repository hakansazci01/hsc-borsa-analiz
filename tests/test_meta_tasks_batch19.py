"""Meta 19. parti — hata/kart/ikon/rozet/akış testleri."""

from __future__ import annotations

from ui import meta_tasks_batch19 as m


def test_g1_login_error():
    r = m.login_error_message("Kullanıcı adı veya şifre hatalı\nTraceback...")
    assert r["visible"] is True and r["sade"] is True
    assert "Traceback" not in r["message"]
    assert m.login_error_message("")["ok"] is False


def test_g2_weekly_card():
    r = m.weekly_card(-0.216, -18.16, "DURAKLAT")
    assert r["verdict"] == "NO-GO" and r["durum"] == "DURAKLAT"
    assert m.weekly_card(None, 1, "x")["ok"] is False


def test_g3_icon_consistency():
    assert m.icon_consistency([18, 18, 18])["consistent"] is True
    assert m.icon_consistency([18, 20])["consistent"] is False
    assert m.icon_consistency([])["ok"] is False


def test_g4_health_badge():
    r = m.health_badge(4, True, True)
    assert r["badge"] == "YESIL" and r["healthy"] is True
    assert m.health_badge(2, True, True)["badge"] == "KIRMIZI"
    assert m.health_badge("x", True, True)["ok"] is False


def test_g5_full_flow():
    r = m.full_flow(True, True, True)
    assert r["all_ok"] is True and r["live_opened"] is False
    assert m.full_flow(True, False, True)["all_ok"] is False
