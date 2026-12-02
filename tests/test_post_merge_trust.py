"""Birleştirme sonrası güven/katılım testleri — canlı YOK."""

from __future__ import annotations

from ui import post_merge_trust as pmt


def test_mapping_measure():
    m = pmt.panel_mapping()
    assert m["ok"] is True and m["count"] >= 5
    r = pmt.measure()
    assert r["ok"] is True and r["panels"] >= 5
    assert r["live_allowed"] is False


def test_audit_never_go():
    a = pmt.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
