"""Meta ::DEV23 — parametre sürümleme + roll-back testleri. Kağıt üstü."""
from __future__ import annotations

from pathlib import Path

from ui import param_versions as pv

ROOT = Path(__file__).resolve().parent.parent


def test_snapshot_digest_and_whitelist(tmp_path, monkeypatch):
    monkeypatch.setattr(pv, "LEDGER_PATH", tmp_path / "p.jsonl")
    r = pv.snapshot({"signal_weights": {"trend": 0.5},
                     "security": {"allow_real_orders": True},
                     "live_trading": {"enabled": True}}, note="ilk")
    assert r["ok"] is True and r["version"] == 1
    cur = pv.current()
    assert "security" not in cur["params"] and "live_trading" not in cur["params"]
    assert cur["sha256"] == pv.digest(cur["params"])
    assert cur["live_allowed"] is False

    # Aynı parametreler aynı hash (değişmez/tekrarlanabilir).
    r2 = pv.snapshot({"signal_weights": {"trend": 0.5}}, note="ayni")
    assert r2["sha256"] == r["sha256"]
    assert r2["version"] == 2  # append-only


def test_rollback_is_new_version(tmp_path, monkeypatch):
    monkeypatch.setattr(pv, "LEDGER_PATH", tmp_path / "p.jsonl")
    pv.snapshot({"risk": {"max_position": 1}}, note="v1")
    pv.snapshot({"risk": {"max_position": 5}}, note="v2")
    before = len(pv.versions())
    rb = pv.rollback(1, note="geri al")
    assert rb["ok"] is True and rb["rolled_back_from"] == 1
    assert rb["version"] == before + 1
    assert pv.current()["params"] == {"risk": {"max_position": 1}}
    assert pv.current()["sha256"] == pv.versions()[2]["sha256"]

    missing = pv.rollback(999)
    assert missing["ok"] is False and missing["reason"] == "surum_yok"
    assert pv.audit()["verdict"] == "NO-GO"


def test_no_config_write_capability():
    """config.yaml'e YAZMA YOK — yalnızca kendi defterine append."""
    import ast

    source = (ROOT / "ui" / "param_versions.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    doc = ast.get_docstring(tree, clean=False)
    code_strings = [n.value for n in ast.walk(tree)
                    if isinstance(n, ast.Constant) and isinstance(n.value, str)
                    and n.value != doc]
    assert "config.yaml" not in code_strings  # docstring'de bahsetmek yazma değil
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = node.func.attr if isinstance(node.func, ast.Attribute) \
                else getattr(node.func, "id", "")
            # Defter dışına yazma/silme çağrısı olmamalı.
            assert name not in {"unlink", "rmdir", "replace", "truncate"}


def test_param_endpoints(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    import ui.param_versions as pvimod
    from backend.app.main import app

    monkeypatch.setattr(pvimod, "LEDGER_PATH", tmp_path / "p.jsonl")
    with TestClient(app) as c:
        snap = c.post("/params/snapshot", json={
            "params": {"risk": {"x": 1}}, "note": "test"})
        lst = c.get("/params/versions")
        rb = c.post("/params/rollback/1")
    assert snap.status_code == 200 and snap.json()["ok"] is True
    assert lst.status_code == 200 and lst.json()["verdict"] == "NO-GO"
    assert rb.status_code == 200 and rb.json()["rolled_back_from"] == 1
