"""Öngörücü bakım testleri — canlı YOK."""

from __future__ import annotations

from ui import predictive_maintenance as pm


def test_forecast():
    flat = pm.forecast([1, 1, 1, 1, 1])
    rising = pm.forecast([1, 2, 3, 4, 5])
    assert flat["ok"] is True and flat["risk"] <= 0.1
    assert rising["ok"] is True and rising["slope"] > 0
    assert rising["predicted"] > rising["slope"]
    assert pm.forecast([1])["ok"] is False


def test_audit_never_go():
    a = pm.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
