"""Emeklilik politikası testleri — canlı YOK."""

from __future__ import annotations

from ui import deprecation as dp


def test_evaluate():
    keep = dp.evaluate("hac", {"days_no_impact": 5})
    assert keep["eligible"] is False
    retire = dp.evaluate("eski_kontrol", {"days_no_impact": 45,
                                           "data_source_removed": True})
    assert retire["eligible"] is True and len(retire["reasons"]) == 2
    assert dp.policy()["criteria"][0]


def test_audit_never_go():
    a = dp.audit({"a": {"fully_merged": True}, "b": {"days_no_impact": 1}})
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["eligible"] == 1 and a["live_allowed"] is False
