"""Birleştirme sonrası TCO testleri — canlı YOK."""

from __future__ import annotations

from ui import post_merge_tco as pmt


def test_measure():
    m = pmt.measure()
    assert m["ok"] is True and m["after_controls"] < 72
    assert m["saved_tl"] > 0 and m["ratio_after"] > m["ratio_before"]
    assert m["live_allowed"] is False


def test_audit_never_go():
    a = pmt.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
