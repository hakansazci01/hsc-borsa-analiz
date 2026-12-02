"""Emeklilik taraması testleri — canlı YOK, silme YOK."""

from __future__ import annotations

from ui import retirement_scan as rs


def test_scan():
    s = rs.scan()
    assert s["ok"] is True and s["effective_controls"] == 53
    assert len(s["criteria"]) == 5 and s["live_allowed"] is False


def test_audit_never_go():
    a = rs.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
