"""Birleştirme sonrası performans testleri — canlı YOK."""

from __future__ import annotations

from ui import post_merge_perf as pmp


def test_measure():
    m = pmp.measure()
    assert m["ok"] is True and m["before"] == 72 and m["after"] < 72
    assert m["improved"] is True
    assert m["render_after_ms"] < m["render_before_ms"]
    assert m["mem_after_kb"] < m["mem_before_kb"]
    assert m["live_allowed"] is False


def test_audit_never_go():
    a = pmp.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
