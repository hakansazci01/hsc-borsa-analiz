"""Birleştirme sonrası dokümantasyon testleri — canlı YOK."""

from __future__ import annotations

from ui import post_merge_docs as pmd


def test_measure():
    m = pmd.measure()
    assert m["ok"] is True and m["modules"] >= 30 and m["indexed"] >= 30
    assert m["undocumented"] == 0 and m["live_allowed"] is False


def test_audit():
    a = pmd.audit()
    assert a["verdict"] in ("NO-GO", "İNCELENECEK") and a["go"] is False
    assert a["live_allowed"] is False
