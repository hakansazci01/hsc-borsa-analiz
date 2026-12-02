"""Emir zaman aşımı testleri — emir YOK, canlı YOK."""

from __future__ import annotations

import time

from ui import order_timeout as ot


def test_check_active_expired():
    now = time.time()
    rows = [{"id": "a", "ts": now - 5}, {"id": "b", "ts": now - 100}]
    r = ot.check(rows, now=now)
    assert r["active"] == 1 and r["expired"] == 1
    assert ot.check([], now=now)["total"] == 0


def test_mark_stale(tmp_path, monkeypatch):
    monkeypatch.setattr(ot, "AUDIT_PATH", tmp_path / "timeout.jsonl")
    now = time.time()
    rows = [{"id": "a", "ts": now - 5}, {"id": "b", "ts": now - 100}]
    r = ot.mark_stale(rows, now=now)
    assert r["marked"] == 1
    a = ot.audit(rows)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
