"""Ölçeklenebilirlik testleri — canlı YOK."""

from __future__ import annotations

from ui import scalability as sc


def test_project():
    p = sc.project(51, 100)
    assert p["ok"] is True and p["projected_render_ms"] == 2500.0
    assert p["projected_verify_min"] == 18.0
    assert p["render_ok"] is True and p["verify_ok"] is False
    assert sc.project(0, 100)["ok"] is False
    assert sc.project(100, 50)["ok"] is False


def test_audit_never_go():
    a = sc.audit(51, 100)
    assert a["verdict"] == "ÖLÇEK-RİSKİ" and a["go"] is False
    assert a["sustainable"] is False and a["live_allowed"] is False
    ok = sc.audit(51, 60)
    assert ok["sustainable"] is True
