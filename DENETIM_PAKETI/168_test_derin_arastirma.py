# -*- coding: utf-8 -*-
"""::DEV203 — geniş veri taraması, gerçek emir YOK."""
from __future__ import annotations

from ui import derin_arastirma as da
from ui import order_gate


def test_signals_are_finite():
    prices = [100 + i * 0.3 + (i % 9) for i in range(300)]
    for sig in da.families(prices).values():
        assert len(sig) == len(prices)
        import math
        assert all(math.isfinite(float(x)) for x in sig)


def test_sweep_returns_no_go_evidence():
    prices = [100 + i * 0.2 + (i % 7) for i in range(400)]
    rows = da.sweep(prices, symbol="TEST", interval="1h")
    assert rows and len(rows) == 24  # 4 aile × 2 mod × 3 lambda
    assert all(r["passes"] is False for r in rows)
    assert all(r["dsr"] is not None for r in rows)


def test_sweep_refuses_when_real_orders_allowed(monkeypatch):
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": False, "live_allowed": True})
    assert da.sweep([100 + i for i in range(400)]) == []
