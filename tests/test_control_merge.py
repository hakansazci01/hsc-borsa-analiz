"""Kontrol birleştirme testleri — canlı YOK."""

from __future__ import annotations

from ui import control_merge as cm


def test_candidates():
    c = cm.candidates()
    assert c["ok"] is True and c["n_groups"] >= 5
    assert c["potential_savings"] >= 15
    assert all(g["count"] >= 2 and g["saves"] >= 1 for g in c["groups"])


def test_audit_never_go():
    a = cm.audit(52)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["projected"] < a["current"] and a["live_allowed"] is False
