"""Birleştirme sonrası dil testleri — canlı YOK."""

from __future__ import annotations

from ui import post_merge_language as pml


def test_measure():
    m = pml.measure()
    assert m["ok"] is True and m["terms"] >= 10
    assert m["no_go_stable"] is True and m["live_allowed"] is False


def test_audit_never_go():
    a = pml.audit()
    assert a["verdict"] in ("NO-GO", "İNCELENECEK") and a["go"] is False
    assert a["live_allowed"] is False
