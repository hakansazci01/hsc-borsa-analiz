# -*- coding: utf-8 -*-
"""::DEV228 — birleşik kâr odaklı kağıt katmanı; emir YOK."""
from __future__ import annotations

import random

import numpy as np

from ui import kar_odakli as ko, order_gate


def _seri(n: int = 600) -> list[float]:
    rnd = random.Random(11)
    p = [100.0]
    for _ in range(n - 1):
        p.append(max(1.0, p[-1] * (1 + rnd.gauss(0, 0.004))))
    return p


def test_cost_floor_by_asset():
    assert ko.maliyet("BIST") > 0
    assert ko.maliyet("KRIPTO") > 0


def test_exit_modes_run_and_are_distinct(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False, "verdict": "NO-GO"})
    s = _seri()
    results = {m: ko.simulate(s, cost_pct=0.6, exit_mode=m)
               for m in ko.EXIT_MODES}
    assert all(r["ran"] for r in results.values())
    counts = {r["trades"] for r in results.values()}
    assert len(counts) > 1  # çıkış kuralı işlem sayısını değiştiriyor


def test_cost_charged_once_per_round_trip(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False, "verdict": "NO-GO"})
    s = _seri()
    # Giriş eşiğini maliyetten bağımsız tut ki aynı işlemler karşılaşılsın.
    low = ko.simulate(s, cost_pct=0.2, threshold_pct=0.0)
    high = ko.simulate(s, cost_pct=0.6, threshold_pct=0.0)
    assert low["trades"] == high["trades"]
    assert abs((low["net_pct"] - high["net_pct"])
               - low["trades"] * 0.4) < 1e-4


def test_evaluate_never_goes(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False, "verdict": "NO-GO"})
    r = ko.evaluate(_seri(), cost_pct=0.6)
    assert r["ran"] is True and r["verdict"] == "NO-GO"
    assert r["go"] is False and r["live_allowed"] is False
    assert "dsr" in r and "pbo" in r


def test_refuses_when_gate_open(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": False, "live_allowed": True})
    assert ko.evaluate(_seri(), cost_pct=0.6)["ran"] is False
