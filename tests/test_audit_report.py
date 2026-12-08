"""Meta ::DEV29 — salt okunur denetim raporu testleri. NO-GO, dosya yazma YOK."""
from __future__ import annotations

from pathlib import Path

from ui import audit_report as ar


def test_html_report_contract():
    r = ar.build(20)
    assert r["ok"] is True and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False and r["entries"] >= 0
    assert "<!doctype html>" in r["html"]
    assert "NO-GO" in r["html"] and "canli" not in r["html"].lower()
    assert len(r["sha256"]) == 16
    assert ar.audit()["verdict"] == "NO-GO"


def test_html_escapes_and_no_write():
    import ast

    r = ar.build(5)
    assert "&lt;" not in r["html"]  # bizim veri etiket içermiyor
    tree = ast.parse((Path(__file__).resolve().parent.parent /
                      "ui" / "audit_report.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = node.func.attr if isinstance(node.func, ast.Attribute) \
                else getattr(node.func, "id", "")
            assert name not in {"write_text", "unlink", "mkdir"}


def test_report_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/report?limit=10")
    assert r.status_code == 200 and r.json()["ok"] is True
    j = r.json()
    assert j["verdict"] == "NO-GO" and j["live_allowed"] is False
    assert "<html" in j["html"]
