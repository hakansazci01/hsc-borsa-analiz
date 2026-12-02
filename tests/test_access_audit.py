"""Erişim denetimi testleri — gizli değer YOK, canlı YOK."""

from __future__ import annotations

import time

from ui import access_audit as aa


def test_summarize():
    now = time.time()
    events = [
        {"action": "session_start", "device": "MOBİL", "ts": now},
        {"action": "login", "device": "MOBİL", "ts": now},
        {"action": "navigate", "device": "MASAÜSTÜ", "ts": now},
    ]
    s = aa.summarize(events)
    assert s["sessions"] == 2 and s["devices"]["MOBİL"] == 2
    assert s["suspicious"] is False and s["live_allowed"] is False


def test_suspicious_and_audit():
    now = time.time()
    events = [{"action": "session_start", "device": "MOBİL", "ts": now}
              for _ in range(6)]
    assert aa.summarize(events)["suspicious"] is True
    a = aa.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
