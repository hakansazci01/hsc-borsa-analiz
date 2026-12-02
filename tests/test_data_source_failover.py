"""Veri kaynağı yedeği testleri — canlı YOK."""

from __future__ import annotations

import pandas as pd

from ui import data_source_failover as dsf


def _frame():
    return pd.DataFrame({"Open": [100, 101, 102], "High": [101, 102, 103],
                         "Low": [99, 100, 101], "Close": [100, 101, 102],
                         "Volume": [1, 2, 3]})


def test_snapshot_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(dsf, "SNAPSHOT_DIR", tmp_path / "snap")
    assert dsf.save_snapshot(None, "X", "4h")["ok"] is False
    w = dsf.save_snapshot(_frame(), "X", "4h")
    assert w["ok"] is True
    r = dsf.load_snapshot("X", "4h")
    assert r["ok"] is True and len(r["frame"]) == 3 and r["stale"] is False
    assert dsf.load_snapshot("YOK", "4h")["ok"] is False


def test_failover_and_audit(tmp_path, monkeypatch):
    monkeypatch.setattr(dsf, "SNAPSHOT_DIR", tmp_path / "snap2")
    dsf.save_snapshot(_frame(), "X", "4h")
    ok = dsf.fetch_with_failover("X", "4h", 3, primary=lambda *a: _frame())
    assert ok["source"] == "primary" and ok["stale"] is False
    fb = dsf.fetch_with_failover("X", "4h", 3, primary=lambda *a: None)
    assert fb["source"] == "disk_snapshot" and fb["ok"] is True
    none = dsf.fetch_with_failover("Z", "4h", 3, primary=lambda *a: None)
    assert none["ok"] is False
    a = dsf.audit("X", "4h")
    assert a["verdict"] == "NO-GO" and a["backup_exists"] is True
    assert a["live_allowed"] is False
