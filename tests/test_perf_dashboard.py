"""Meta ::DEV25 — performans profilleme testleri. Salt okunur, NO-GO."""
from __future__ import annotations

import json
import time

import pytest

from backend.app.core import perf_dashboard as pd


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    p = tmp_path / "perf.jsonl"
    rows = [
        {"kind": "render", "seconds": 1.2, "over": False},
        {"kind": "render", "seconds": 9.0, "over": True},
        {"kind": "verify", "seconds": 190.0, "over": False},
    ]
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    monkeypatch.setenv("HSC_PERF_FILE", str(p))
    return p


def test_aggregate_budgets_and_flags(ledger):
    a = pd.aggregate({"p95_ms": 120.0})
    assert a["ok"] is True and a["verdict"] == "NO-GO"
    assert a["live_allowed"] is False
    assert a["render"]["samples"] == 2 and a["render"]["last"] == 9.0
    assert a["render"]["over"] is True
    assert a["verify"]["last"] == 190.0 and a["verify"]["over"] is False
    assert a["ws"]["p95_ms"] == 120.0 and a["ws"]["over"] is False
    assert a["breaches"] == 1
    assert "render_asimi" in a["flags"]

    bad = pd.aggregate({"p95_ms": 900.0})
    assert "ws_p95_asimi" in bad["flags"] and bad["ws"]["over"] is True


def test_empty_fail_closed(tmp_path, monkeypatch):
    monkeypatch.setenv("HSC_PERF_FILE", str(tmp_path / "yok.jsonl"))
    a = pd.aggregate()
    assert a["render"]["samples"] == 0 and a["render"]["last"] is None
    assert a["flags"] == [] and a["verdict"] == "NO-GO"


def test_perf_endpoint():
    from fastapi.testclient import TestClient
    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/perf")
    assert r.status_code == 200 and r.json()["ok"] is True
    j = r.json()
    assert j["verdict"] == "NO-GO" and j["live_allowed"] is False
    assert "render" in j and "verify" in j and "ws" in j
