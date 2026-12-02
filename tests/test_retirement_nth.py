"""N'inci emeklilik testleri — canlı YOK."""

from __future__ import annotations

from ui import retirement_nth as rn


def test_evaluate():
    e = rn.evaluate(3)
    assert e["ok"] is True and e["gain"] > 0 and e["worth_it"] is True
    assert rn.evaluate(999)["ok"] is False


def test_audit_never_go():
    a = rn.audit(3)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
