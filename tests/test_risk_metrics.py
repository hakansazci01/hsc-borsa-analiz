"""Meta ::DEV21 — portföy risk metrikleri testleri. Salt okunur, NO-GO."""
from __future__ import annotations

from ui import risk_metrics as rm


def test_drawdown_volatility_concentration():
    # Zirve 100, dip 40 → 60 drawdown.
    assert rm.max_drawdown([100.0, -20.0, -40.0, 80.0]) == 60.0
    assert rm.max_drawdown([]) == 0.0
    vol = rm.volatility([1.0, 2.0, 3.0, 4.0])
    assert vol is not None and vol > 0
    assert rm.volatility([5.0]) is None

    conc = rm.concentration([
        {"symbol": "BTC_TRY", "net": -80.0},
        {"symbol": "ETH_TRY", "net": -20.0},
    ])
    assert conc == {"symbol": "BTC_TRY", "share": 0.8}
    assert rm.concentration([]) is None
    assert rm.concentration([{"symbol": "X", "net": 0.0}]) is None


def test_metrics_contract():
    m = rm.metrics()
    assert m["ok"] is True and m["go"] is False and m["verdict"] == "NO-GO"
    assert m["live_allowed"] is False
    assert isinstance(m["samples"], int) and "max_drawdown" in m
    a = rm.audit()
    assert a["go"] is False and a["verdict"] == "NO-GO"


def test_risk_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/risk?limit=10")
    assert r.status_code == 200 and r.json()["ok"] is True
    j = r.json()
    assert j["verdict"] == "NO-GO" and j["live_allowed"] is False
    assert "max_drawdown" in j and "samples" in j
