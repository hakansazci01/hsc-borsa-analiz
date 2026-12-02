"""Birleştirme sonrası hata bütçesi testleri — canlı YOK."""

from __future__ import annotations

from ui import post_merge_errors as pme


def test_measure():
    m = pme.measure()
    assert m["ok"] is True and m["before"] == 72 and m["after"] < 72
    assert m["budget_remaining"] is not None and m["live_allowed"] is False


def test_audit_never_go():
    a = pme.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
