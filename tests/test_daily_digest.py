"""Meta ::DEV42 — günün özeti testleri. Salt okunur, e-posta YOK."""
from __future__ import annotations

from backend.app.core import daily_digest as dd


def test_digest_contract():
    r = dd.digest(10)
    assert r["ok"] is True and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False and r["window_hours"] == 24
    assert isinstance(r["decisions"], int) and isinstance(r["nogo_count"], int)
    assert r["decisions"] >= 0


def test_digest_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/digest?limit=5")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert r.json()["verdict"] == "NO-GO" and r.json()["live_allowed"] is False
