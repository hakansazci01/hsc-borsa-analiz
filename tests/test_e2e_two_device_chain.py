"""Meta ::DEV12 + Gemini — uçtan uca iki cihaz hata zinciri.

WS kopma → offline kuyruk → TTL → replay guard → /sync gap recovery →
yakınsama (convergence). Tek tek modüller değil, ZİNÇİR birlikte sınanır.
Canlı emir YOK, NO-GO korunur.
"""
from __future__ import annotations

import time

import pytest


@pytest.fixture(autouse=True)
def _fresh_backend(monkeypatch):
    import backend.app.main as m
    from backend.app.core.command_ttl import CommandReplayGuard
    from backend.app.core.protocol import SequenceTracker

    tracker = SequenceTracker()
    monkeypatch.setattr(m, "_tracker", tracker)
    monkeypatch.setattr(m, "_REPLAY_GUARD", CommandReplayGuard())
    monkeypatch.setattr(m, "_CONNECTIONS", {})
    monkeypatch.setattr(m, "_CONNECTED", {})
    return tracker


def _drain(ws, n):
    for _ in range(n):
        ws.receive_json()


def test_two_device_failure_chain(_fresh_backend):
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        # 1) İki cihaz bağlanır, catch-up alır (senkron başlangıç)
        with c.websocket_connect("/ws/seq?device=mobil") as mobil, \
                c.websocket_connect("/ws/seq?device=masaustu") as masa:
            n = c.get("/state").json()["events"]
            _drain(mobil, n)
            _drain(masa, n)

            # 2) Mobil komut → fan-out (SSOT) + done ack
            payload = {"type": "command", "action": "navigate",
                       "target": "/ana_panel", "seq": 1,
                       "client_order_id": "E2E-CHAIN-1"}
            mobil.send_json(payload)
            b1 = mobil.receive_json()
            b2 = masa.receive_json()
            assert b1["type"] == b2["type"] == "broadcast"
            assert b1["seq"] == b2["seq"]
            assert mobil.receive_json()["status"] == "done"

            # 3) Replay (aynı id) → yan etki YOK, sadece rejected ack
            mobil.send_json(payload)
            r = mobil.receive_json()
            assert r["status"] == "rejected"
            assert r["effect"] == "duplicate_client_order_id"

            # 4) Bayat komut (TTL aşımı) → yan etki YOK
            mobil.send_json({"type": "command", "action": "focus_page",
                             "seq": 2, "client_order_id": "E2E-CHAIN-STALE",
                             "queued_epoch": (time.time() - 9999) * 1e6})
            r = mobil.receive_json()
            assert r["status"] == "rejected" and r["effect"] == "bayat_komut"

        # 5) Kopma sonrası /sync gap recovery — kaçırılan olaylar gelir
        head = c.get("/sync").json()["head_seq"]
        missed = c.get("/sync?after_seq=0").json()
        assert missed["ok"] is True and missed["head_seq"] == head
        assert len(missed["events"]) == head
        assert [e["seq"] for e in missed["events"]] == list(range(1, head + 1))
        assert all(e["live_allowed"] is False for e in missed["events"])

        # 6) Yakınsama — iki cihaz aynı seq'ye gelir, duplicate atlanır
        for ev in missed["events"]:
            assert _fresh_backend.apply("mobil", ev["seq"], effect_ok=True)["applied"]
            assert _fresh_backend.apply("masaustu", ev["seq"], effect_ok=True)["applied"]
            # aynı olay ikinci kez gelse DE seq ilerlemez (idempotent)
            assert _fresh_backend.apply("mobil", ev["seq"], effect_ok=True)["duplicate"]
        assert _fresh_backend.last_seen("mobil") == head
        assert _fresh_backend.last_seen("masaustu") == head
        assert head == 1  # sadece geçerli komut yayınlandı; replay/bayat RED


def test_order_gate_never_opens_during_chain():
    from ui import order_gate

    assert order_gate.allow_real_orders() is False
    for method, path in (("POST", "/orders"), ("DELETE", "/orders/1")):
        assert order_gate.guard(method, path)[0] is False
