"""Birleştirme sonrası erişilebilirlik testleri — canlı YOK."""

from __future__ import annotations

from ui import post_merge_accessibility as pma


def test_measure():
    m = pma.measure()
    assert m["ok"] is True and m["panels"] == 5
    assert m["text_present"] is True and m["live_allowed"] is False


def test_audit_never_go():
    a = pma.audit()
    assert a["verdict"] in ("NO-GO", "İNCELENECEK") and a["go"] is False
    assert a["live_allowed"] is False
