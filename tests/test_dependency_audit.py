"""Bağımlılık denetimi testleri — canlı YOK."""

from __future__ import annotations

from ui import dependency_audit as da


def test_installed_and_critical():
    p = da.installed()
    assert p["ok"] is True and p["count"] > 10
    c = da.critical_status()
    assert c["ok"] is True and c["versions"]["streamlit"] is not None
    assert c["healthy"] is True


def test_pip_check_and_audit():
    r = da.pip_check()
    assert r["ok"] is True
    a = da.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["online_cve_scan_needed"] is True and a["live_allowed"] is False
