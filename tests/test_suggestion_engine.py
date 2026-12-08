"""Meta ::DEV14 — akıllı öneri motoru testleri. ASLA uygulanmaz, NO-GO."""
from __future__ import annotations

import ast
from pathlib import Path

from ui import suggestion_engine as se

ROOT = Path(__file__).resolve().parent.parent


def test_suggestions_contract():
    s = se.suggest()
    assert s["ok"] is True and s["verdict"] == "NO-GO"
    assert s["live_allowed"] is False and s["applied_any"] is False
    assert isinstance(s["suggestions"], list) and len(s["suggestions"]) >= 1
    for item in s["suggestions"]:
        assert item["applied"] is False and item["live_allowed"] is False
        assert {"code", "title", "rationale"} <= set(item)
    assert se.audit()["applied_any"] is False


def test_no_apply_capability():
    """Öneri motorunda yazma/apply fonksiyonu OLmamalı (AST)."""
    tree = ast.parse((ROOT / "ui" / "suggestion_engine.py").read_text(encoding="utf-8"))
    names = {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    assert not any(w in n.lower() for n in names for w in ("apply", "write", "save", "set_config"))
    bad = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = node.func.attr if isinstance(node.func, ast.Attribute) \
                else getattr(node.func, "id", "")
            if name in {"write_text", "open", "setattr", "putenv"}:
                bad.append(name)
    assert not bad


def test_suggestions_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/suggestions?limit=10")
    assert r.status_code == 200 and r.json()["ok"] is True
    j = r.json()
    assert j["verdict"] == "NO-GO" and j["applied_any"] is False
    assert all(s["applied"] is False for s in j["suggestions"])
