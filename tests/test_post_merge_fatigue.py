"""Birleştirme sonrası yorgunluk testleri — canlı YOK."""

from __future__ import annotations

from ui import post_merge_fatigue as pmf


def test_measure():
    m = pmf.measure()
    assert m["ok"] is True and m["before"] == 72 and m["after"] < 72
    assert m["visible_saved"] > 0 and m["simple_still_needed"] is True
    assert m["simple_level"] == "düşük" and m["live_allowed"] is False


def test_audit_never_go():
    a = pmf.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
