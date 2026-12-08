"""Meta ::DEV57 — performans bütçesi paneli, salt okunur, GO vermez."""
from __future__ import annotations

from ui import performance_panel as pp


def test_snapshot_contract():
    r = pp.snapshot()
    assert r["ok"] is True and r["go"] is False and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False and r["budget_seconds"] == 300
    assert isinstance(r["verify_history"], list) and len(r["verify_history"]) <= 5
    assert all(isinstance(x, float) for x in r["verify_history"])
    assert r["pytest_count"] is None or r["pytest_count"] > 0
    assert r["apk_bytes"] is None or r["apk_bytes"] > 0
    assert isinstance(r["breaches"], int) and r["breaches"] >= 0
    assert "GO kararı kullanıcıda" in r["reason"]


def test_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/performance/panel")
    assert r.status_code == 200 and r.json()["verdict"] == "NO-GO"
    assert r.json()["go"] is False and r.json()["live_allowed"] is False
    assert "verify_history" in r.json()
