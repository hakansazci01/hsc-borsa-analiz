"""Araştırma paneli testleri — canlı YOK, brüt YOK."""

from __future__ import annotations

from ui import research_panel as r


def test_g1_summary_panel():
    out = r.summary_panel({"hac": "NO-GO", "pbo": "NO-GO", "holm": "NO-GO"})
    assert out["all_no_go"] is True and out["shown"] == 3
    assert r.summary_panel(None)["ok"] is False


def test_g2_descriptions():
    out = r.method_descriptions(list(r.METHODS.keys()))
    assert out["described"] == 3 and not out["missing"]


def test_g3_auto_rerun():
    assert r.auto_rerun(True, {"hac": "NO-GO"})["rerun"] is True
    assert r.auto_rerun(False, {"hac": "NO-GO"})["rerun"] is False


def test_g4_live_lock():
    out = r.live_lock({"hac": "NO-GO", "pbo": "NO-GO", "holm": "NO-GO"})
    assert out["blocked"] is True and out["live_allowed"] is False
    assert r.live_lock({"hac": "GO-ADAYI"})["blocked"] is False


def test_g5_full_summary():
    out = r.full_summary({"ok": True}, {"ok": True}, {"blocked": True})
    assert out["all_ok"] is True and out["verdict"] == "NO-GO"
