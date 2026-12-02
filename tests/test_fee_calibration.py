# -*- coding: utf-8 -*-
"""::DEV218 — gerçek komisyonla maliyet kalibrasyonu; emir YOK."""
from __future__ import annotations

from ui import fee_calibration as fc
from ui import order_gate


def test_models_with_injected_fees():
    def fake(_path, signed=False):
        return True, {"data": {"takerCommission": "0.001",
                               "makerCommission": "0.001"}}

    m = fc.models(fake)
    assert m["config_conservative"]["cost_pct"] == 0.6
    assert m["real_taker"]["cost_pct"] == 0.5
    assert m["real_maker"]["cost_pct"] == 0.2


def test_missing_fees_fail_closed():
    assert fc.models(lambda *_a, **_k: (False, {})) == fc.models(
        lambda *_a, **_k: (False, {}))
    assert "real_maker" not in fc.models(lambda *_a, **_k: (False, {}))


def test_compare_never_goes():
    prices = [100 + i * 0.3 + (i % 7) for i in range(900)]
    r = fc.compare(prices, lambda *_a, **_k: (False, {}))
    assert r["ok"] is True and r["verdict"] == "NO-GO"
    assert r["go"] is False and r["live_allowed"] is False


def test_refuses_when_real_orders_allowed(monkeypatch):
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": False, "live_allowed": True})
    assert fc.compare([100 + i for i in range(900)])["ran"] is False
