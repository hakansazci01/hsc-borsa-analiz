"""Kullanıcı kılavuzu testleri — canlı YOK."""

from __future__ import annotations

from ui import guide_summary as gs


def test_summary_content():
    s = gs.summary()
    assert s["ok"] is True and "KULLANICI KILAVUZU" in s["text"]
    assert s["controls"] == gs.total_controls()
    assert s["categories"] == 5 and s["controls"] >= 30
    assert "NO-GO" in s["text"] and s["live_allowed"] is False


def test_audit_never_go():
    a = gs.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
