"""Meta ::DEV6 — WS gecikme bütçesi testleri (<500 ms p95). Canlı emir YOK."""
from __future__ import annotations

from backend.app.core.latency import BUDGET_MS, LatencyTracker, percentile


def test_percentile_and_budget():
    assert percentile([]) is None
    assert percentile([100, 200, 300], 95) == 200  # nearest-rank
    t = LatencyTracker()
    assert t.report("mobil")["within_budget"] is True
    for _ms in range(100):
        t.add("mobil", 100.0)
    t.add("mobil", 900.0)  # %1'den az — p95 hâlâ bütçe içinde
    r = t.report("mobil")
    assert r["samples"] == 101 and r["p95_ms"] == 100.0
    assert r["within_budget"] is True and r["budget_ms"] == BUDGET_MS
    assert r["live_allowed"] is False


def test_metrics_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    c = TestClient(app)
    r = c.get("/metrics")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert r.json()["live_allowed"] is False
