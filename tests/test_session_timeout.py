"""Oturum zaman aşımı testleri — gizli değer YOK, canlı YOK."""

from __future__ import annotations

import time

from ui import session_timeout as st


def test_status_active_expired():
    now = time.time()
    active = st.status(now - 5 * 60, now=now)
    expired = st.status(now - 40 * 60, now=now)
    assert active["status"] == "AKTİF" and active["expired"] is False
    assert expired["status"] == "OTURUM_SONA_ERDİ" and expired["expired"] is True
    assert st.status("x")["ok"] is False


def test_observe_record_audit(tmp_path, monkeypatch):
    monkeypatch.setattr(st, "LEDGER_PATH", tmp_path / "timeout.jsonl")
    now = time.time()
    events = [
        {"action": "session_start", "user": "u1", "device": "MOBİL", "ts": now - 40 * 60},
        {"action": "session_start", "user": "u2", "device": "MASAÜSTÜ", "ts": now - 60},
    ]
    o = st.observe(events, now=now)
    assert o["sessions"] == 2 and o["expired"] == 1
    key, state = next((k, s) for k, s in o["states"].items() if s["expired"])
    assert st.record(key, state)["ok"] is True
    assert st.record(key, o["states"][next(k for k in o["states"] if not o["states"][k]["expired"])])["ok"] is False
    a = st.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
