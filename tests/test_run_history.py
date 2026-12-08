"""Meta ::DEV13 + Gemini — run geçmişi grafiği testleri. Salt okunur, NO-GO."""
from __future__ import annotations

from ui import run_history as rh


def test_series_contract_and_trend(tmp_path, monkeypatch):
    from ui import decision_audit as da
    monkeypatch.setattr(da, "LEDGER_PATH", tmp_path / "d.jsonl")
    da.record(reason_code="net<=0", net=-10.0, now=1000.0)
    da.record(reason_code="hodl_yenilemedi", net=-2.0, now=2000.0)
    s = rh.series()
    assert s["ok"] is True and s["verdict"] == "NO-GO"
    assert s["live_allowed"] is False and s["count"] == 2
    assert [p["net"] for p in s["points"]] == [-10.0, -2.0]
    assert s["trend"] == "iyilesiyor"
    assert len(s["buckets"]) >= 1
    assert sum(b["count"] for b in s["buckets"]) == 2
    assert rh.audit()["go"] is False


def test_history_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/history?limit=10")
    assert r.status_code == 200 and r.json()["ok"] is True
    j = r.json()
    assert j["verdict"] == "NO-GO" and j["live_allowed"] is False
    assert isinstance(j["points"], list) and "buckets" in j
