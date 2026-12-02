# -*- coding: utf-8 -*-
"""::DEV — gerçek varlıklar tek kaynağı: alınmış vs anlık değer + komisyon."""
from __future__ import annotations

import json
from pathlib import Path

from ui import gercek_varliklar as gv


def _buy_row(ts: int = 100) -> dict:
    return {
        "kind": "ORDER", "date": "29.11.2026", "side": "BUY",
        "symbol": "SOL_TRY", "qty": 0.028, "ts": ts, "user": "u",
        "result": {"ok": True, "data": {"data": {
            "executedPrice": "3581", "executedQty": "0.028",
            "orderId": 11, "isMaker": False,
        }}},
    }


def test_dolum_ve_komisyon(monkeypatch, tmp_path):
    led = tmp_path / "ledger.jsonl"
    sell_row = {
        "kind": "ORDER", "date": "29.11.2026", "side": "SELL",
        "symbol": "XRP_TRY", "qty": 2.1, "ts": 200, "user": "u",
        "result": {"ok": True, "exit": "47", "entry": "47.01"},
    }
    led.write_text("\n".join([json.dumps(_buy_row()), json.dumps(sell_row)]),
                   encoding="utf-8")
    monkeypatch.setattr(gv, "LEDGER", led)
    rows = gv._kayitlar()
    d = [gv._dolum(r) for r in rows]
    assert d[0]["side"] == "BUY" and d[0]["px"] == 3581
    assert d[1]["side"] == "SELL" and d[1]["px"] == 47


def test_snapshot_alis_ve_anlik_deger(monkeypatch, tmp_path):
    led = tmp_path / "ledger.jsonl"
    led.write_text(json.dumps(_buy_row()), encoding="utf-8")
    monkeypatch.setattr(gv, "LEDGER", led)
    monkeypatch.setattr(gv.fee_guard, "live_fees", lambda: {
        "ok": True, "maker_pct": 0.001, "taker_pct": 0.002, "source": "test"})
    monkeypatch.setattr(gv._bt, "_request", lambda *a, **k: (True, {
        "code": 0, "data": {"accountAssets": [
            {"asset": "SOL", "free": "0.028", "locked": "0"},
            {"asset": "TRY", "free": "1535.72", "locked": "0"},
        ]}}))
    monkeypatch.setattr(gv, "_fiyat", lambda s: 3668.0 if s == "SOL_TRY" else 0)
    s = gv.snapshot()
    assert s["ok"] is True
    assert len(s["varliklar"]) == 1
    v = s["varliklar"][0]
    assert v["sembol"] == "SOL_TRY" and v["adet"] == 0.028
    assert v["alis_degeri_try"] > 0 and v["anlik_degeri_try"] > v["alis_degeri_try"]
    assert v["kz_try"] > 0 and v["kz_yuzde"] > 0
    assert s["ozet"]["nakit_try"] == 1535.72
    assert s["ozet"]["taker"] == 0.002
    assert any(x["islem"] == "AL" and x["komisyon_try"] > 0
               for x in s["islemler"])


def test_baglanti_ve_endpoint():
    root = Path(__file__).resolve().parent.parent
    page = (root / "app_pages" / "varliklarim.py").read_text(encoding="utf-8")
    assert "gercek_varliklar as gv" in page
    assert "ALINMIŞ DEĞER" in page and "ŞU ANKİ DEĞER" in page
    app = (root / "streamlit_app.py").read_text(encoding="utf-8")
    assert "varliklarim.py" in app
    api = (root / "backend" / "app" / "main.py").read_text(encoding="utf-8")
    assert '@app.get("/varliklar")' in api
    dart = (root / "app" / "lib" / "core" / "gercek_varliklar.dart").read_text(encoding="utf-8")
    assert "/varliklar" in dart
