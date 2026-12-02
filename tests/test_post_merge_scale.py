"""Birleştirme sonrası ölçek testleri — canlı YOK."""

from __future__ import annotations

from ui import post_merge_scale as pms


def test_measure():
    m = pms.measure()
    assert m["ok"] is True and m["effective_controls"] < 72
    assert m["under_limit"] is True and m["projected_100_ok"] is True
    assert m["verify_min"] < 15 and m["live_allowed"] is False


def test_audit_never_go():
    a = pms.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["under_limit"] is True and a["live_allowed"] is False
