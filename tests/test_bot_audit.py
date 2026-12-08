"""Meta ::DEV73 — bot canlı emir sızıntısı denetimi."""
from __future__ import annotations

from ui import bot_audit as ba


def test_no_live_order_leak():
    r = ba.snapshot()
    assert r["ok"] is True and r["go"] is False and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False
    assert r["files_scanned"] >= 100
    assert r["order_calls"] >= 1
    assert r["guarded"] == r["order_calls"]
    assert r["flags"] == []
    assert r["config_lock"] is True and r["env_lock"] is True


def test_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/bot/audit")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert r.json()["go"] is False and r.json()["flags"] == []
