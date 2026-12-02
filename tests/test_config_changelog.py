"""Config değişim denetimi testleri — gizli değer YOK, canlı YOK."""

from __future__ import annotations

from ui import config_changelog as cc


def test_snapshot_idempotent(tmp_path, monkeypatch):
    p = tmp_path / "cfglog.jsonl"
    monkeypatch.setattr(cc, "LEDGER_PATH", p)
    r1 = cc.snapshot(actor="test", path=p)
    r2 = cc.snapshot(actor="test", path=p)
    assert r1["ok"] is True and r1["changed"] is True
    assert r2["changed"] is False and r2["hash"] == r1["hash"]
    assert "secret" not in str(r1).lower() and r1["live_allowed"] is False


def test_history_audit(tmp_path, monkeypatch):
    monkeypatch.setattr(cc, "LEDGER_PATH", tmp_path / "log.jsonl")
    cc.snapshot(actor="test")
    a = cc.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["snapshots"] >= 1 and a["live_allowed"] is False
