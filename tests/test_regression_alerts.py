"""Meta ::DEV24 — regresyon alarmı testleri. Öneri, ASLA otomatik uygulanmaz."""
from __future__ import annotations

from ui import regression_alerts as rg


def test_analyze_contract():
    a = rg.analyze()
    assert a["ok"] is True and a["verdict"] == "NO-GO"
    assert a["live_allowed"] is False and a["applied_any"] is False
    assert isinstance(a["alerts"], list)
    for al in a["alerts"]:
        assert al["applied"] is False and al["live_allowed"] is False
        assert {"code", "message", "rollback_suggestion"} <= set(al)
    assert rg.audit()["applied_any"] is False


def test_no_apply_capability():
    import ast
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    tree = ast.parse((root / "ui" / "regression_alerts.py").read_text(encoding="utf-8"))
    names = {n.name for n in ast.walk(tree)
             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    assert not any(w in n.lower() for n in names
                   for w in ("apply", "write", "save", "rollback_to"))


def test_regression_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/regressions?limit=20")
    assert r.status_code == 200 and r.json()["ok"] is True
    j = r.json()
    assert j["verdict"] == "NO-GO" and j["applied_any"] is False
    assert isinstance(j["alerts"], list)
