"""Meta ::DEV11 — tek sayfa sağlık/komit paneli testleri. NO-GO korunur."""
from __future__ import annotations

from ui import health_panel as hp


def test_aggregate_contract():
    a = hp.aggregate()
    assert a["ok"] is True and a["go"] is False and a["verdict"] == "NO-GO"
    assert a["live_allowed"] is False and a["paper_only"] is True
    assert "masaustu" in a["sync"] and "mobil" in a["sync"]
    assert isinstance(a["decisions"]["ranked_all"], list)
    assert {"fingerprint", "matches"} <= set(a["replay"])
    assert {"hash", "snapshots"} <= set(a["config"])
    assert {"last_status", "breaches"} <= set(a["budget"])


def test_audit_and_ranking(tmp_path, monkeypatch):
    from ui import decision_audit as da
    monkeypatch.setattr(da, "LEDGER_PATH", tmp_path / "d.jsonl")
    da.record(reason_code="A_neden", net=-1, now=1000.0)
    da.record(reason_code="A_neden", net=-2, now=2000.0)
    da.record(reason_code="B_neden", net=-3, now=3000.0)
    a = hp.aggregate()
    top = a["decisions"]["top_reasons"]
    assert top[0]["reason"] == "A_neden" and top[0]["count"] == 2
    assert top[1]["reason"] == "B_neden"  # Gemini: sıralı neden özeti
    assert hp.audit()["verdict"] == "NO-GO"


def test_health_panel_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/health/panel")
    assert r.status_code == 200 and r.json()["ok"] is True
    j = r.json()
    assert j["verdict"] == "NO-GO" and j["live_allowed"] is False
    assert j["paper_only"] is True
    assert {"p95_ms", "within_budget"} <= set(j["latency"])
    assert "head_seq" in j["sync"] and "top_reasons" in j["decisions"]
