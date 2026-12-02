"""Mobil/kılavuz/canlı veri/kilit testleri — canlı YOK."""

from __future__ import annotations

from ui import research_panel_mobile as r


def test_g1_mobile_desc():
    out = r.mobile_descriptions(list(r.METHODS.keys()))
    assert out["all_shown"] is True and out["shown"] == 3


def test_g2_guide():
    assert r.guide_updated("Araştırma özeti: HAC+PBO+Holm → NO-GO")["updated"] is True
    assert r.guide_updated("eski kılavuz")["updated"] is False


def test_g3_auto_update():
    assert r.auto_update_on_data(True, "eski", "yeni")["updated"] is True
    assert r.auto_update_on_data(False, "eski", "yeni")["updated"] is False


def test_g4_daily_lock():
    assert r.daily_lock_log([{"locked": True}, {"locked": True}])["logged"] is True
    assert r.daily_lock_log([{"locked": False}])["logged"] is False


def test_g5_full():
    out = r.full_research_checks({"mobil": True, "kilavuz": True, "veri": True, "kilit": True})
    assert out["all_ok"] is True and out["verdict"] == "NO-GO"
