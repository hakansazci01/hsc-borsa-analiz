"""Üçüncü emeklilik testleri — canlı YOK."""

from __future__ import annotations

from ui import retirement_third as rt


def test_evaluate_third():
    e = rt.evaluate_third()
    assert e["ok"] is True and e["gain"] > 0 and e["worth_it"] is True
    assert e["live_allowed"] is False


def test_audit_never_go():
    a = rt.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
