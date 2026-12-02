"""Kill-switch drill testleri — ağ YOK, emir YOK."""

from __future__ import annotations

from ui import kill_switch_test as kst


def test_drill_blocks_all():
    d = kst.drill()
    assert d["ok"] is True and d["tested"] == len(kst.ORDER_REQUESTS)
    assert d["leaked"] == 0 and d["blocked"] == d["tested"]
    assert d["reads_allowed"] is True and d["live_allowed"] is False


def test_audit_no_go():
    a = kst.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["leaked"] == 0 and a["live_allowed"] is False
