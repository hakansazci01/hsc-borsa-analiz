# -*- coding: utf-8 -*-
"""::DEV — gün sonu kâr tahmini gerçek veriden hesaplanır, uydurmaz."""
from __future__ import annotations

import json
from pathlib import Path

from ui import kar_tahmini as kt


def _yaz(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")


def test_dolum_ve_gerceklesen_kar(monkeypatch, tmp_path):
    led = tmp_path / "ledger.jsonl"
    _yaz(led, [
        {"kind": "ORDER", "date": "29.11.2026", "side": "BUY", "symbol": "XRP_TRY",
         "qty": 1.0, "ts": 1, "user": "u",
         "result": {"ok": True, "data": {"data": {
             "executedPrice": "50", "executedQty": "1"}}}},
        {"kind": "ORDER", "date": "29.11.2026", "side": "SELL", "symbol": "XRP_TRY",
         "qty": 1.0, "ts": 2, "user": "u",
         "result": {"ok": True, "exit": "52", "entry": "50", "net": 1.9}},
    ])
    monkeypatch.setattr(kt, "LEDGER", led)
    kapali, acik = kt._islem_gecmisi()
    assert len(kapali) == 1
    assert kapali[0]["net_pct"] > 0
    assert "XRP_TRY" not in acik


def test_tahmin_gercek_degerleri_kullananir(monkeypatch, tmp_path):
    led = tmp_path / "ledger.jsonl"
    _yaz(led, [
        {"kind": "ORDER", "date": "29.11.2026", "side": "BUY", "symbol": "XRP_TRY",
         "qty": 1.0, "ts": 1, "user": "u",
         "result": {"ok": True, "data": {"data": {
             "executedPrice": "50", "executedQty": "1"}}}},
        {"kind": "ORDER", "date": "29.11.2026", "side": "SELL", "symbol": "XRP_TRY",
         "qty": 1.0, "ts": 2, "user": "u",
         "result": {"ok": True, "exit": "49", "entry": "50", "net": -1.1}},
    ])
    monkeypatch.setattr(kt, "LEDGER", led)
    monkeypatch.setattr(kt.fee_guard, "live_fees", lambda: {
        "ok": True, "maker_pct": 0.001, "taker_pct": 0.002})
    monkeypatch.setattr(kt.tr_scalper, "available_try", lambda: 500.0)
    monkeypatch.setattr(kt.ke, "real_positions", lambda u: {})
    monkeypatch.setattr(kt.ke, "auto_status", lambda u: {
        "kalan_emir": 2, "kalan_try": 200.0})
    monkeypatch.setattr(kt, "canli_fiyat", lambda s: 50.0)
    kt._CACHE["data"] = None
    r = kt.tahmin("u")
    assert r["ok"] is True
    assert r["islem_sayisi"] == 1 and r["ort_net_pct"] < 0
    assert r["tahmin_alt"] <= r["tahmin_merkez"] <= r["tahmin_ust"]
    assert r["guven"] == "DÜŞÜK"
    assert "garanti değildir" in r["not"]


def test_panel_baglantisi():
    root = Path(__file__).resolve().parent.parent
    panel = (root / "app_pages" / "bot_durumu.py").read_text(encoding="utf-8")
    assert "kar_tahmini as _kt" in panel and "Gün sonu TAHMİN" in panel
