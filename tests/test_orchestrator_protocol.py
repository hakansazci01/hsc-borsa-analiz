"""ORK-2 — seq'li WebSocket sözleşmesi testleri. Canlı emir YOK."""
from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient

import backend.app.main as main_mod
from backend.app.core.protocol import SequenceTracker, build_ack
from backend.app.main import app

client = TestClient(app)


@pytest.fixture
def fresh_ws_state():
    """#30 — WS global state'ini test başına izole et (manager + tracker).

    Üretim uçları `main_mod.manager` (app.ws.manager.manager) kullanır;
    `backend.app.ws.manager` ayrı bir modül kopyasıdır. Bu yüzden fixture
    yanlış kopyayı değil, endpointin gerçekten kullandığı nesneyi sıfırlar.
    """
    ws_manager = main_mod.manager
    prev_tracker = main_mod._tracker
    prev_replay_guard = main_mod._REPLAY_GUARD
    prev_connections_map = dict(main_mod._CONNECTIONS)
    prev_connected_map = dict(main_mod._CONNECTED)
    prev_manager_tracker = ws_manager.sequence_tracker
    prev_connections = dict(ws_manager.active_connections)
    prev_client_states = dict(ws_manager.client_states)
    prev_seq_counter = ws_manager._seq_counter
    prev_command_handlers = dict(ws_manager._command_handlers)
    prev_broadcast_lock = ws_manager._broadcast_lock

    # Fresh instances (gerçek endpointin kullandığı sınıflardan)
    main_mod._tracker = type(prev_tracker)()
    main_mod._REPLAY_GUARD = type(prev_replay_guard)()
    main_mod._CONNECTIONS.clear()
    main_mod._CONNECTED.clear()
    ws_manager.sequence_tracker = type(prev_manager_tracker)()
    ws_manager.active_connections.clear()
    ws_manager.client_states.clear()
    ws_manager._seq_counter = 0
    ws_manager._command_handlers.clear()
    ws_manager._broadcast_lock = asyncio.Lock()

    try:
        yield main_mod._tracker
    finally:
        main_mod._tracker = prev_tracker
        main_mod._REPLAY_GUARD = prev_replay_guard
        main_mod._CONNECTIONS.clear()
        main_mod._CONNECTIONS.update(prev_connections_map)
        main_mod._CONNECTED.clear()
        main_mod._CONNECTED.update(prev_connected_map)
        ws_manager.sequence_tracker = prev_manager_tracker
        ws_manager.active_connections.clear()
        ws_manager.active_connections.update(prev_connections)
        ws_manager.client_states.clear()
        ws_manager.client_states.update(prev_client_states)
        ws_manager._seq_counter = prev_seq_counter
        ws_manager._command_handlers.clear()
        ws_manager._command_handlers.update(prev_command_handlers)
        ws_manager._broadcast_lock = prev_broadcast_lock


def test_ack_only_done_after_effect():
    ok = build_ack(7, True, "navigated")
    bad = build_ack(7, False, "sayfa_yok")
    assert ok.status == "done" and ok.effect == "navigated"
    assert bad.status == "pending" and bad.live_allowed is False


def test_sequence_tracker_fail_closed():
    t = SequenceTracker()
    e1 = t.publish({"price": 1})
    e2 = t.publish({"price": 2})
    assert [e["seq"] for e in t.catch_up("mobil")] == [1, 2]
    assert t.apply("mobil", 1, effect_ok=False)["last_seen_seq"] == 0
    assert t.apply("mobil", 2, effect_ok=True)["ok"] is False  # atlama yok
    assert t.apply("mobil", 1, effect_ok=True)["last_seen_seq"] == 1
    assert t.apply("mobil", 1, effect_ok=True)["duplicate"] is True
    assert t.apply("mobil", 2, effect_ok=True)["last_seen_seq"] == 2
    assert t.catch_up("mobil") == []
    assert e1["live_allowed"] is False and e2["type"] == "broadcast"


def test_ws_seq_contract_two_messages(fresh_ws_state):
    with client.websocket_connect("/ws/seq?device=mobil") as ws:
        ws.send_json({"type": "command", "seq": 1, "action": "navigate",
                      "target": "/ana_panel", "device": "mobil"})
        broadcast = ws.receive_json()
        ack = ws.receive_json()
    assert broadcast["type"] == "broadcast" and broadcast["seq"] >= 1
    assert broadcast["fencing_token"] == 1
    assert ack["type"] == "ack" and ack["status"] == "done"
    assert ack["live_allowed"] is False


def test_fanout_to_other_device(fresh_ws_state):
    """Bir cihazın komutu diğer cihazda görünür (SSOT fan-out)."""
    with client.websocket_connect("/ws/seq?device=mobil") as a:
        with client.websocket_connect("/ws/seq?device=masaustu") as b:
            # fresh_ws_state tracker'ı sıfırladı: catch-up kuyruğu BOŞ, drain yok.
            a.send_json({"type": "command", "seq": 1, "action": "status_request",
                         "target": "NO-GO", "device": "mobil"})
            ma = [a.receive_json(), a.receive_json()]
            mb = b.receive_json()
    assert any(m["type"] == "broadcast" for m in ma)
    assert any(m["type"] == "ack" and m.get("status") == "done" for m in ma)
    assert mb["type"] == "broadcast" and mb["payload"]["from"] == "mobil"


def test_sync_gap_recovery_endpoint():
    before = client.get("/sync").json()["head_seq"]
    r = client.get(f"/sync?after_seq={before}")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert r.json()["head_seq"] >= before
    assert all(e["seq"] > before for e in r.json()["events"])
    assert r.json()["live_allowed"] is False


def test_confirmed_only_after_effect():
    t = SequenceTracker()
    assert t.confirmed("mobil")["seq"] is None
    t.publish({"x": 1})
    t.apply("mobil", 1, effect_ok=False)
    assert t.confirmed("mobil")["seq"] is None  # tick YOK
    t.apply("mobil", 1, effect_ok=True)
    c = t.confirmed("mobil")
    assert c["seq"] == 1 and c["at"] and c["live_allowed"] is False


def test_connected_devices_tracked():
    with client.websocket_connect("/ws/seq?device=mobil"):
        state = client.get("/state").json()
        assert state["connected"]["mobil"] >= 1
        assert state["live_allowed"] is False
    state = client.get("/state").json()
    assert state["connected"]["mobil"] == 0


def test_ws_seq_invalid_action_pending():
    with client.websocket_connect("/ws/seq?device=masaustu") as ws:
        # Önceki testlerden kalan catch-up olayları gelebilir; ack gelene kadar oku.
        ack = None
        ws.send_json({"type": "command", "seq": 2, "action": "place_order",
                      "device": "masaustu"})
        for _ in range(8):
            msg = ws.receive_json()
            if msg.get("type") == "ack":
                ack = msg
                break
    assert ack is not None and ack["status"] == "pending"
