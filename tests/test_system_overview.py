"""Meta ::DEV41 — tek sayfa sistem özeti testleri. NO-GO, salt okunur."""
from __future__ import annotations

from backend.app.core import system_overview as so


def test_overview_contract():
    r = so.snapshot(10)
    assert r["ok"] is True and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False
    for key in ("health", "risk", "last_decision", "regressions",
                "freshness", "decision_count"):
        assert key in r
    assert r["health"]["paper_only"] is True
    assert isinstance(r["regressions"], list)


def test_overview_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/overview")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert r.json()["verdict"] == "NO-GO" and r.json()["live_allowed"] is False
