"""Anomali tespiti testleri — canlı YOK."""

from __future__ import annotations

from ui import anomaly_detection as ad


def test_snapshot_read_detect(tmp_path, monkeypatch):
    p = tmp_path / "anom.jsonl"
    monkeypatch.setattr(ad, "ANOMALY_PATH", p)
    assert ad.snapshot({})["ok"] is False
    for i in range(6):
        ad.snapshot({"grid_pnl": -100 + i, "kontrol": 10})
    d = ad.detect()
    assert d["ok"] is True
    ad.snapshot({"grid_pnl": -500, "kontrol": 10})
    d2 = ad.detect()
    assert any(a["metric"] == "grid_pnl" and a["direction"] == "düşüş"
               for a in d2["alerts"])


def test_audit_never_go(tmp_path, monkeypatch):
    monkeypatch.setattr(ad, "ANOMALY_PATH", tmp_path / "a.jsonl")
    a = ad.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
