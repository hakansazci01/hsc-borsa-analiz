"""Değer ölçümü testleri — canlı YOK."""

from __future__ import annotations

from ui import value_measurement as vm


def test_estimate():
    e = vm.estimate()
    assert e["ok"] is True and e["value_tl"] > 0
    assert e["value_tl"] == sum(vm.VALUE_ITEMS.values())
    assert e["ratio"] is not None and e["live_allowed"] is False


def test_audit_never_go():
    a = vm.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["worth_it"] is False and a["live_allowed"] is False
