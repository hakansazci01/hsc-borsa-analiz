"""Bağımsız denetim testleri — birim tutarlılık, canlı bayrak, ölü kod."""

from __future__ import annotations

from ui import independent_audit as ia


def test_unit_consistency():
    u = ia.unit_consistency()
    assert u["ok"] is True and u["consistent"] is True
    assert u["fixed_round_trip_bps"] == 60.0
    assert all(u["checks"].values())


def test_arithmetic_spotchecks():
    a = ia.arithmetic_spotchecks()
    assert a["ok"] is True and a["consistent"] is True
    assert all(a["checks"].values())


def test_live_flag_scan_clean():
    r = ia.live_flag_scan()
    assert r["ok"] is True and r["clean"] is True
    assert r["hits"] == [] and r["files_scanned"] > 10


def test_dead_code_and_full_audit():
    d = ia.dead_code_scan()
    assert d["ok"] is True
    a = ia.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["unit_consistent"] is True and a["live_flags_clean"] is True
    assert a["live_allowed"] is False
