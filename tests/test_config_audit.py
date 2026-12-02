"""Yapılandırma denetimi testleri — canlı YOK."""

from __future__ import annotations

from ui import config_audit as ca


def test_scan_flags_locked():
    s = ca.scan_flags()
    assert s["ok"] is True and s["locked"] is True
    assert len(s["rows"]) == len(ca.DANGEROUS)
    assert all(r["safe"] for r in s["rows"])


def test_files_and_audit():
    f = ca.config_files()
    assert f["ok"] is True and "config.yaml" in f["present"]
    a = ca.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["unsafe"] == [] and a["live_allowed"] is False
