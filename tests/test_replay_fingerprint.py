"""Replay fingerprint testleri — canlı YOK, salt okunur."""

from __future__ import annotations

from ui import replay_fingerprint as rf


def test_fingerprint_deterministic():
    a = rf.fingerprint()
    b = rf.fingerprint()
    assert a["ok"] is True and a["sha256"] == b["sha256"]
    assert len(a["files"]) >= 8 and a["live_allowed"] is False
    for needed in ("ui/watch_alerts.py", "ui/alert_feed.py",
                   "ui/alert_scheduler.py", "backend/app/main.py"):
        assert needed in rf.CRITICAL  # ::DEV172 alarm yolu kanıt kapsamında


def test_record_verify_audit(tmp_path, monkeypatch):
    monkeypatch.setattr(rf, "LEDGER_PATH", tmp_path / "fp.jsonl")
    r = rf.record()
    assert r["ok"] is True
    v = rf.verify()
    assert v["matches"] is True
    a = rf.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
