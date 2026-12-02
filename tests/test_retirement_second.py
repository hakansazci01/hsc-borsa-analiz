"""İkinci emeklilik testleri — canlı YOK."""

from __future__ import annotations

from ui import retirement_second as rs2


def test_evaluate_second():
    e = rs2.evaluate_second()
    assert e["ok"] is True and e["gain"] > 0
    assert e["worth_it"] is True and e["live_allowed"] is False


def test_audit_never_go():
    a = rs2.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
