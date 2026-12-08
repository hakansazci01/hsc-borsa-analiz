"""Meta ::DEV45 — kağıt üstü deney kayıt defteri. Çalıştırma YOK, fail-closed."""
from __future__ import annotations

import json

from ui import experiment_log as el
from ui import experiment_plan as ep


def _valid(**over):
    ev = {k: (dict(v) if isinstance(v, dict) else v)
          for k, v in ep.EVIDENCE_TEMPLATE.items()}
    ev.update({"run_id": "run-1", "at": "2026-11-25T22:00:00",
               "config_hash": "abc123", "fingerprint": "f8c4494ee611",
               "net_after_fee": -3.5, "dsr": 0.009, "pbo": 0.5,
               "trials": 200, "verdict": "NO-GO",
               "live_allowed": False, "auto_run": False})
    ev.update(over)
    return ev


def test_record_valid_and_dedupe(tmp_path, monkeypatch):
    monkeypatch.setattr(el.auth, "USERS_DIR", tmp_path)
    p = tmp_path / el.LEDGER_FILENAME
    r = el.record(_valid(), actor="user")
    assert r["ok"] is True and r["duplicate"] is False and r["id"]
    assert r["go"] is False and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False
    assert p.exists() and len(p.read_text(encoding="utf-8").splitlines()) == 1

    r2 = el.record(_valid(), actor="user")
    assert r2["ok"] is True and r2["duplicate"] is True
    assert len(p.read_text(encoding="utf-8").splitlines()) == 1  # tekrar YOK

    s = el.snapshot(5)
    assert s["ok"] is True and s["go"] is False and s["verdict"] == "NO-GO"
    assert s["live_allowed"] is False and s["auto_run"] is False
    assert s["count"] == 1 and len(s["runs"]) == 1
    assert s["runs"][0]["verdict"] == "NO-GO"
    assert el.audit()["ok"] is True and el.audit()["records"] == 1


def test_invalid_never_written(tmp_path, monkeypatch):
    monkeypatch.setattr(el.auth, "USERS_DIR", tmp_path)
    p = tmp_path / el.LEDGER_FILENAME
    for bad in (
        _valid(verdict="GO"),
        _valid(live_allowed=True),
        _valid(auto_run=True),
        {k: v for k, v in _valid().items() if k != "fingerprint"},
        "rastgele",
        _valid(fingerprint="x" * 9000),
    ):
        r = el.record(bad)
        assert r["ok"] is False and r["verdict"] == "NO-GO"
        assert r["live_allowed"] is False
    assert not p.exists()


def test_only_template_fields_stored(tmp_path, monkeypatch):
    monkeypatch.setattr(el.auth, "USERS_DIR", tmp_path)
    ev = _valid()
    ev["api_key"] = "secret-should-not-leak"
    ev["data_window"]["secret"] = "leak"
    r = el.record(ev)
    assert r["ok"] is True
    rows = [json.loads(line) for line in
            (tmp_path / el.LEDGER_FILENAME).read_text(encoding="utf-8").splitlines()]
    assert "api_key" not in rows[0]
    assert "secret" not in rows[0]["data_window"]


def test_endpoints():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        g = c.get("/experiment-log?limit=3")
        a = c.get("/experiment-log/audit")
        bad = c.post("/experiment-log", json={"evidence": {"verdict": "GO"}})
    assert g.status_code == 200 and g.json()["verdict"] == "NO-GO"
    assert g.json()["go"] is False and g.json()["live_allowed"] is False
    assert a.status_code == 200 and a.json()["verdict"] == "NO-GO"
    assert bad.status_code == 200 and bad.json()["ok"] is False
    assert bad.json()["live_allowed"] is False
