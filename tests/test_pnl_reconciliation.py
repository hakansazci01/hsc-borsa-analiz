"""Günlük P&L mutabakat testleri — canlı YOK."""

from __future__ import annotations

from ui import pnl_reconciliation as pr


def test_reconcile_clean():
    paper = [{"at": "2026-11-25T10:00:00", "status": "completed", "net_pnl": 10.0}]
    dec = [{"at": "2026-11-25T10:00:00", "net_pnl": 10.0}]
    r = pr.reconcile(paper=paper, decisions=dec, day="2026-11-25")
    assert r["consistent"] is True and r["diff"] == 0
    assert r["verdict"] == "NO-GO" and r["live_allowed"] is False


def test_mismatch_detected():
    paper = [{"at": "2026-11-25T10:00:00", "status": "completed", "net_pnl": 10.0}]
    dec = [{"at": "2026-11-25T10:00:00", "net_pnl": 7.0}]
    r = pr.audit(paper=paper, decisions=dec, day="2026-11-25")
    assert r["consistent"] is False and r["diff"] == 3.0
    assert r["live_allowed"] is False
