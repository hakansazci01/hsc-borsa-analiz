"""Birleştirme sonrası güvenlik testleri — canlı YOK."""

from __future__ import annotations

from ui import post_merge_security as pms


def test_measure():
    m = pms.measure()
    assert m["ok"] is True and m["secure"] is True
    assert m["unsafe"] == [] and m["hardcoded_secrets"] == 0
    assert m["live_allowed"] is False


def test_audit_never_go():
    a = pms.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["secure"] is True and a["live_allowed"] is False
