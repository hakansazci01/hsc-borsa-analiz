"""Pozisyon tezi arşivi — neden/ne geçersiz kılardı/nasıl kapandı."""

from __future__ import annotations

import json

from ui import position_thesis as pt


def test_ac_ve_kapat_akisi(tmp_path, monkeypatch):
    monkeypatch.setattr(pt, "THESES", tmp_path / "tez.jsonl")
    pt.ac("BTC_TRY", price=100000.0, strategy="rsi2_rev",
          thesis="RSI dip", invalidation="%2 hedef")
    pt.kapat("BTC_TRY", exit_price=102000.0, reason="hedef", net_pct=1.8,
             strategy="rsi2_rev")
    rows = pt.son()
    assert [r["olay"] for r in rows] == ["AC", "KAPAT"]
    assert rows[0]["tez"] == "RSI dip"
    assert rows[1]["net_pct"] == 1.8
    assert all(r["live_allowed"] is False for r in rows)


def test_snapshot_sir_icerir_mi(tmp_path, monkeypatch):
    monkeypatch.setattr(pt, "THESES", tmp_path / "tez.jsonl")
    pt.ac("ETH_TRY", price=100.0, strategy="edge", thesis="test",
          invalidation="test")
    snap = pt.snapshot()
    metin = json.dumps(snap)
    assert snap["verdict"] == "NO-GO" and snap["live_allowed"] is False
    for sır in ("token", "chat_id", "api_key", "secret"):
        assert sır not in metin.lower()
