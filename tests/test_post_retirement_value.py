"""Emeklilik sonrası değer testleri — canlı YOK."""

from __future__ import annotations

from ui import post_retirement_value as prm


def test_measure():
    m = prm.measure()
    assert m["ok"] is True and m["before"] == 53 and m["after"] <= 53
    assert m["ratio_after"] is not None and m["live_allowed"] is False


def test_audit_never_go():
    a = prm.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
