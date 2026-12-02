"""Fonlama/gecelik maliyet testleri — senaryo, canlı YOK."""

from __future__ import annotations

from ui import funding_cost as fc


def test_overnight_and_drag():
    r = fc.overnight_cost(506.0, annual_rate=0.10, hours=12)
    assert r["ok"] is True and r["cost"] > 0
    assert fc.overnight_cost(506.0, hours=0)["cost"] == 0
    d = fc.holding_drag(506.0, annual_rate=0.10, days=50)
    assert d["ok"] is True and abs(d["total_cost"] - d["per_day"] * 50) < 1e-6
    assert fc.overnight_cost(-1)["ok"] is False


def test_grid_funding_and_audit():
    r = fc.grid_funding(-275.0, 506.0, annual_rate=0.10, days=50)
    assert r["ok"] is True and r["net_pnl"] < r["gross_pnl"]
    assert r["worse"] is True
    a = fc.audit(-275.0, 506.0, annual_rate=0.10, days=50)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["funding_cost"] > 0 and a["live_allowed"] is False
