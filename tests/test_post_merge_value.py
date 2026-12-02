"""Birleştirme sonrası değer ölçümü testleri — canlı YOK."""

from __future__ import annotations

from ui import post_merge_value as pmv


def test_measure():
    m = pmv.measure()
    assert m["ok"] is True and m["before_controls"] == 72
    assert m["saved_controls"] > 0 and m["after_controls"] < 72
    assert m["ratio_after"] is not None and m["ratio_after"] > m["ratio_before"]
    assert m["maint_after_h"] < m["maint_before_h"]
    assert m["live_allowed"] is False


def test_audit_never_go():
    a = pmv.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["target_met"] is True and a["live_allowed"] is False
