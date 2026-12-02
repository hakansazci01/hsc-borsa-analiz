"""Bakım maliyeti testleri — canlı YOK."""

from __future__ import annotations

from ui import maintenance_cost as mc


def test_estimate_and_sustainability():
    e = mc.estimate(55)
    assert e["ok"] is True and e["hours"] == 5.5
    s = mc.sustainability(e["hours"])
    assert s["sustainable"] is True and s["level"] == "orta"
    assert mc.sustainability(20)["sustainable"] is False
    assert mc.estimate(-1)["ok"] is False


def test_audit_never_go():
    a = mc.audit(55)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
