# -*- coding: utf-8 -*-
"""::DEV207 — purged doğrulama; gerçek emir YOK."""
from __future__ import annotations

from ui import order_gate, purged_validation as pv


def test_purged_folds_have_embargo():
    folds = pv.purged_folds(1200, folds=6)
    assert folds
    for train_end, test_end in folds:
        assert train_end < test_end
        assert test_end - train_end >= pv.EMBARGO - 1


def test_validate_never_goes():
    prices = [100 + i * 0.3 + (i % 7) * 0.2 for i in range(900)]
    r = pv.validate(prices)
    assert r["ok"] is True and r["verdict"] == "NO-GO"
    assert r["go"] is False and r["live_allowed"] is False
    if r["ran"]:
        assert "holdout_net_pct" in r and "passes" in r


def test_refuses_when_real_orders_allowed(monkeypatch):
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": False, "live_allowed": True})
    assert pv.validate([100 + i for i in range(900)])["ran"] is False
