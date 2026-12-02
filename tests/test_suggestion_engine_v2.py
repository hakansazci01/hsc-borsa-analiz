"""Meta ::DEV31 — öneri motoru v2 testleri. ASLA otomatik uygulanmaz."""
from __future__ import annotations

from ui import suggestion_engine_v2 as s2


def test_v2_contract():
    r = s2.suggest()
    assert r["ok"] is True and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False and r["applied_any"] is False
    assert isinstance(r["actions"], list)
    for a in r["actions"]:
        assert a["applied"] is False and a["live_allowed"] is False
        assert {"code", "title", "rationale"} <= set(a)
    assert isinstance(r["v1_suggestions"], list)
    assert isinstance(r["risk_flags"], list)
    assert isinstance(r["regression_codes"], list)
    assert s2.audit()["applied_any"] is False


def test_no_apply_capability():
    import ast
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    tree = ast.parse((root / "ui" / "suggestion_engine_v2.py").read_text(encoding="utf-8"))
    names = {n.name for n in ast.walk(tree)
             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    assert not any(w in n.lower() for n in names
                   for w in ("apply", "write", "save", "rollback_to"))
