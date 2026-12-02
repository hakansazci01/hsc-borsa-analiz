# -*- coding: utf-8 -*-
"""::DEV227 — gün içi mean-reversion; kağıt sinyal, emir YOK."""
from __future__ import annotations

import random

from ui import gunici_meanrev as gm, order_gate


def _seri(n: int = 500) -> list[float]:
    rnd = random.Random(9)
    p = [100.0]
    for _ in range(n - 1):
        p.append(max(1.0, p[-1] * (1 + rnd.gauss(0, 0.008))))
    return p


def test_cost_uses_bist_tarife():
    assert abs(gm.maliyet() - 0.2108) < 1e-4


def test_decision_structure_and_fail_closed(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False, "verdict": "NO-GO"})
    r = gm.karar(_seri())
    assert r["ran"] is True and r["decision"] in {"AL", "BEKLE", "SAT"}
    assert r["verdict"] == "NO-GO" and r["live_allowed"] is False
    assert r["cost_pct"] > 0 and r["threshold"] > 0


def test_refuses_when_gate_open(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": False, "live_allowed": True})
    assert gm.karar(_seri())["decision"] == "BEKLE"
    assert gm.evaluate(_seri())["ran"] is False


def test_evaluate_structure(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False, "verdict": "NO-GO"})
    r = gm.evaluate(_seri())
    assert r["ran"] is True and r["verdict"] == "NO-GO"
    assert "dsr" in r and "pbo" in r
