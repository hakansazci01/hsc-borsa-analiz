"""Güvenlik denetimi testleri — gizli değer loglanmaz, canlı YOK."""

from __future__ import annotations

from ui import security_audit as sa


def test_scan_no_hardcoded_secrets():
    r = sa.scan_hardcoded_secrets()
    assert r["ok"] is True and r["clean"] is True
    assert r["files_scanned"] > 5
    assert all("value" not in h for h in r["hits"])


def test_storage_policy_and_leak_impact():
    p = sa.storage_policy()
    assert p["ok"] is True
    low = sa.leak_impact()
    assert low["severity"] == "DUSUK"
    high = sa.leak_impact(live_enabled=True)
    assert high["severity"] == "KRITIK"
    assert high["live_allowed"] is False


def test_audit_never_go():
    a = sa.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["leak_severity"] == "DUSUK"
    assert a["live_allowed"] is False
