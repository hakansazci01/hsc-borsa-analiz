"""Meta ::DEV28 — strateji karar defteri testleri. Salt okunur, NO-GO."""
from __future__ import annotations

from ui import decision_journal as dj


def test_journal_contract():
    j = dj.journal(5)
    assert j["ok"] is True and j["verdict"] == "NO-GO"
    assert j["live_allowed"] is False and isinstance(j["entries"], list)
    for e in j["entries"]:
        assert {"id", "reason", "net", "risk_flags", "regression",
                "freshness"} <= set(e)
        assert e["status"] == "NO-GO"
        assert isinstance(e["risk_flags"], list)
    assert dj.audit()["verdict"] == "NO-GO"


def test_journal_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/journal?limit=5")
    assert r.status_code == 200 and r.json()["ok"] is True
    j = r.json()
    assert j["verdict"] == "NO-GO" and j["live_allowed"] is False
    assert isinstance(j["entries"], list) and "freshness" in str(j)
