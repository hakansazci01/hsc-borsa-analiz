"""Meta ::DEV22 — haftalık özet testleri. Salt okunur, push YOK, NO-GO."""
from __future__ import annotations

import time

from ui import weekly_summary as wk


def test_weekly_window_and_contract(tmp_path, monkeypatch):
    from ui import decision_audit as da
    monkeypatch.setattr(da, "LEDGER_PATH", tmp_path / "d.jsonl")
    now = time.time()
    da.record(reason_code="net<=0", net=-10.0, now=now - 3600)
    da.record(reason_code="net<=0", net=-20.0, now=now - 7200)
    da.record(reason_code="eski", net=-999.0, now=now - 30 * 24 * 3600)  # pencere dışı

    s = wk.summary(now=now)
    assert s["ok"] is True and s["verdict"] == "NO-GO" and s["live_allowed"] is False
    assert s["decisions"] == 2 and s["net_total"] == -30.0
    assert s["top_reasons"][0]["reason"] == "net<=0"
    assert s["top_reasons"][0]["count"] == 2
    assert all(r["reason"] != "eski" for r in s["top_reasons"])
    assert wk.audit()["decisions"] == 2


def test_weekly_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/weekly?limit=20")
    assert r.status_code == 200 and r.json()["ok"] is True
    j = r.json()
    assert j["verdict"] == "NO-GO" and j["live_allowed"] is False
    assert j["window_days"] == 7 and "top_reasons" in j
