"""Hata bütçesi testleri — canlı YOK."""

from __future__ import annotations

from ui import error_budget as eb


def test_check():
    ok = eb.check(2, 100)
    assert ok["ok"] is True and ok["exceeded"] is False and ok["remaining"] == 3
    bad = eb.check(7, 100)
    assert bad["exceeded"] is True and "DURAKLAT" in bad["action"]
    assert eb.check(-1)["ok"] is False


def test_audit_never_go():
    a = eb.audit(2, 100)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["exceeded"] is False and a["live_allowed"] is False
