# -*- coding: utf-8 -*-
"""::DEV237/238 — grid ve arbitraj kağıt modülleri; emir YOK."""
from __future__ import annotations

import math

from ui import arbitraj, grid_strateji, order_gate


def _seri(n=400):
    return [100.0 + 6.0 * math.sin(i / 7.0) for i in range(n)]


def test_grid_runs_and_counts_orders(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False, "verdict": "NO-GO"})
    r = grid_strateji.backtest(_seri(), cost_pct=0.6, grid_pct=1.0, levels=3)
    assert r["ran"] is True and r["alis"] > 0 and r["satis"] > 0
    assert r["acik_envanter"] >= 0


def test_grid_refuses_when_gate_open(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": False, "live_allowed": True})
    assert grid_strateji.evaluate(_seri(), cost_pct=0.6)["ran"] is False


def test_arbitraj_calc_and_signal(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False, "verdict": "NO-GO"})
    q = {"A": (100.0, 100.1), "B": (101.0, 101.1)}
    r = arbitraj.tara(q, fee_pct=0.1, slip_pct=0.0, min_net_pct=0.4)
    assert r["ran"] is True and len(r["rows"]) == 1
    row = r["rows"][0]
    assert row["alis_borsasi"] == "A" and row["satis_borsasi"] == "B"
    assert abs(row["brut_pct"] - 0.898) < 0.01
    assert row["net_pct"] < row["brut_pct"]  # komisyon düşüldü
    assert r["order_sent"] is False and r["verdict"] == "NO-GO"


def test_arbitraj_gate_and_missing_data(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": False, "live_allowed": True})
    assert arbitraj.tara({"A": (1, 2), "B": (1, 2)})["ran"] is False
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False})
    assert arbitraj.tara({"A": (1, 2)})["ran"] is False
