"""Rotasyon denetimi testleri — canlı YOK, deftere yazmaz."""

from __future__ import annotations

from ui import rotation_policy as rp


def test_check():
    r = rp.check("_binance_tr_test_yok")
    assert r["ok"] is True and r["due"] is True
    assert r["live_allowed"] is False
    r2 = rp.check("x", policy_days=0)
    assert r2["due"] is True


def test_audit_never_go():
    a = rp.audit(("binance_tr", "ntfy"))
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["services"] == 2 and a["dry_run_ok"] is True
    assert a["live_allowed"] is False
