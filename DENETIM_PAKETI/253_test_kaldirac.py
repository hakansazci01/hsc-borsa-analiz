# -*- coding: utf-8 -*-
"""::DEV239 — kaldıraç simülatörü: eğitim, gerçek emir YOK."""
from __future__ import annotations

from ui import kaldirac, order_gate


def test_plan_math(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False, "verdict": "NO-GO"})
    r = kaldirac.plan(100, 5, entry=100, stop_pct=1, take_pct=1)
    assert r["ran"] is True
    assert r["islem_tutari_try"] == 500
    assert r["zarar_try"] == 5 and r["kar_try"] == 5
    assert r["risk_marj_orani"] == 0.05
    assert r["order_sent"] is False and r["verdict"] == "NO-GO"


def test_liquidation_and_equity(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False, "verdict": "NO-GO"})
    sert = kaldirac.simulate(100, 10, [-3, -2, -4, 1])
    assert sert["ran"] is True and sert["likidasyon"] is True
    yatay = kaldirac.simulate(100, 5, [0, 0, 0, 0])
    assert yatay["likidasyon"] is False and yatay["son_ozkaynak_try"] == 100


def test_invalid_and_gate(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False})
    assert kaldirac.plan(0, 5, entry=100)["ran"] is False
    assert kaldirac.plan(100, 200, entry=100)["ran"] is False
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": False, "live_allowed": True})
    assert kaldirac.plan(100, 5, entry=100)["ran"] is False
