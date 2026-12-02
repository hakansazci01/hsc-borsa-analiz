"""Birleştirme sonrası yedekleme testleri — canlı YOK."""

from __future__ import annotations

from ui import post_merge_backup as pmb


def test_measure():
    m = pmb.measure()
    assert m["ok"] is True and m["critical_files"] >= 5
    assert m["isolated_restore_ok"] is True
    assert m["live_allowed"] is False


def test_audit():
    a = pmb.audit()
    assert a["verdict"] in ("NO-GO", "İNCELENECEK") and a["go"] is False
    assert a["live_allowed"] is False
