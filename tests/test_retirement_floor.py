"""Emeklilik taban kuralı testleri — canlı YOK."""

from __future__ import annotations

from ui import retirement_floor as rf


def test_guard():
    ok = rf.guard("eski_denetim")
    assert ok["ok"] is True and ok["next_effective"] == ok["effective"] - 1
    crit = rf.guard("capital_preservation")
    assert crit["ok"] is False and "go_kritik" in crit["reason"]
    assert rf.guard("edge")["ok"] is False


def test_audit_never_go():
    a = rf.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["floor_holds"] is True and a["live_allowed"] is False
