# -*- coding: utf-8 -*-
"""Meta + Gemini ::DEV89 — kilit alarm/log kuralları, spam yok, sızıntı yok."""
from __future__ import annotations

import json
from pathlib import Path

from ui import gate_alerts as ga

ROOT = Path(__file__).resolve().parent.parent


def test_record_cooldown_and_no_secrets(tmp_path, monkeypatch):
    monkeypatch.setattr(ga, "LOG", tmp_path / "gate_alerts.jsonl")
    first = ga.record_if_new("kill_switch", "order_gateway", notify=False)
    second = ga.record_if_new("kill_switch", "network_gate", notify=False)
    assert first["ok"] is True and first["recorded"] is True
    assert second["ok"] is True and second["recorded"] is False
    assert second["reason"] == "cooldown"
    assert len(ga.recent()) == 1

    text = (tmp_path / "gate_alerts.jsonl").read_text(encoding="utf-8")
    assert "bakiye" not in text and "orderId" not in text
    row = json.loads(text.splitlines()[0])
    assert row["verdict"] == "NO-GO" and row["live_allowed"] is False


def test_different_trips_are_recorded(tmp_path, monkeypatch):
    monkeypatch.setattr(ga, "LOG", tmp_path / "gate_alerts.jsonl")
    ga.record_if_new("kill_switch", notify=False)
    ga.record_if_new("halt:daily_loss", notify=False)
    assert len(ga.recent()) == 2


def test_rules_contract():
    s = ga.snapshot()
    assert set(s["rules"]) >= {"kill_switch", "halt", "halt_state_okunamadı"}
    for rule in s["rules"].values():
        assert {"trigger", "action", "notify"} <= set(rule)
    assert s["go"] is False and s["verdict"] == "NO-GO"


def test_endpoint():
    from fastapi.testclient import TestClient
    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/gate/alerts")
    assert r.status_code == 200
    assert r.json()["verdict"] == "NO-GO" and "rules" in r.json()


def test_wiring():
    for name in ("ui/order_gateway.py", "ui/binance_tr_bot.py"):
        src = (ROOT / name).read_text(encoding="utf-8")
        assert "gate_alerts.record_if_new" in src
