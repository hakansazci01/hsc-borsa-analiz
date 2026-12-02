# -*- coding: utf-8 -*-
"""::DEV229 — Gerçek emir defteriyle KAĞIT maker/spread simülasyonu.

Araştırma: kâr odaklı botların geliri fiyat tahmini değil,
`spread + iade − ters seçim − envanter − komisyon` farkıdır
(Hummingbot PMM / Avellaneda–Stoikov / Menkveld 2013).

Bu modül Binance'in anahtarsız kamuya açık emir defterini okur ve:
- spread tabanı: kotasyon, gidiş-dönüş maker komisyonunu aşmalı,
- inventory skew: hedef varlık oranına göre alış/satış büyüklüğü,
- rezervasyon fiyatı: envanter uzaklaştıkça fiyat kaydırması,
- markout: dolum sonrası orta fiyat değişimi (ters seçim ölçütü).

Hesaplar kağıt deftere yazılır. GERÇEK EMİR YOK, sonuç her zaman NO-GO.
"""
from __future__ import annotations

import hashlib
import json
import time
import urllib.request
from pathlib import Path
from typing import Any

from ui import order_gate

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "users" / "maker_spread_ledger.jsonl"
BOOK_URL = "https://api.binance.com/api/v3/ticker/bookTicker?symbol=BTCUSDT"

# Hesabın gerçek komisyonu: maker %0,10 / taker %0,10 (kalibre edilmiş).
MAKER_FEE_PCT = 0.10
ROUND_TRIP_FEE_PCT = 2 * MAKER_FEE_PCT


def book(fetch: Any = None) -> dict[str, float]:
    """En iyi alış/satış fiyatı; hata durumunda boş sözlük."""
    getter = fetch or _fetch_book
    try:
        d = getter()
        bid = float(d["bidPrice"])
        ask = float(d["askPrice"])
        if bid <= 0 or ask <= bid:
            return {}
        return {"bid": bid, "ask": ask, "mid": (bid + ask) / 2.0,
                "spread_pct": (ask - bid) / ((bid + ask) / 2.0) * 100.0}
    except Exception:
        return {}


def _fetch_book() -> dict[str, Any]:
    req = urllib.request.Request(BOOK_URL,
                                 headers={"User-Agent": "Mozilla/5.0 (HSC paper)"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def plan(b: dict[str, float], *, inventory_pct: float = 50.0,
         target_pct: float = 50.0, range_mult: float = 1.0,
         min_edge_pct: float = 0.10) -> dict[str, Any]:
    """Kotasyon planı: spread tabanı + inventory skew + rezervasyon fiyatı."""
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "emir kapısı açık",
                "verdict": "NO-GO", "live_allowed": False}
    if not b:
        return {"ok": True, "ran": False, "reason": "emir defteri yok",
                "verdict": "NO-GO", "live_allowed": False}
    floor = ROUND_TRIP_FEE_PCT + float(min_edge_pct)
    spread_dar = float(b["spread_pct"]) < floor
    if spread_dar:
        return {"ok": True, "ran": False, "reason":
                "gözlenen spread maliyet tabanının altında",
                "spread_pct": round(b["spread_pct"], 6),
                "floor_pct": round(floor, 6),
                "verdict": "NO-GO", "live_allowed": False}
    band = max(5.0, 10.0 * float(range_mult))
    skew = (float(inventory_pct) - float(target_pct)) / band
    skew = max(-1.0, min(1.0, skew))
    # Rezervasyon fiyatı: uzun envanter → daha düşük referans (satışı kolaylaştır).
    reservation = float(b["mid"]) * (1.0 - 0.001 * skew)
    half = float(b["spread_pct"]) / 2.0 / 100.0
    bid_q = reservation * (1.0 - half)
    ask_q = reservation * (1.0 + half)
    buy_factor = max(0.0, min(2.0, 1.0 - skew))
    sell_factor = max(0.0, min(2.0, 1.0 + skew))
    return {"ok": True, "ran": True, "spread_pct": round(b["spread_pct"], 6),
            "floor_pct": round(floor, 6), "reservation": round(reservation, 4),
            "bid": round(bid_q, 4), "ask": round(ask_q, 4),
            "buy_factor": round(buy_factor, 4),
            "sell_factor": round(sell_factor, 4),
            "paper": True, "order_sent": False,
            "verdict": "NO-GO", "go": False, "live_allowed": False}


def markout(before: dict[str, float], after: dict[str, float]) -> float:
    """Dolum sonrası orta fiyat değişimi (baz puan)."""
    if not before or not after:
        return 0.0
    return round((after["mid"] / before["mid"] - 1.0) * 10000.0, 4)


def _last_hash() -> str:
    try:
        lines = LEDGER.read_text(encoding="utf-8").strip().splitlines()
        return str(json.loads(lines[-1]).get("hash", "")) if lines else "0" * 64
    except (OSError, ValueError, IndexError):
        return "0" * 64


def record(row: dict[str, Any]) -> dict[str, Any]:
    """Kağıt kotasyon kaydını zincir-hash'li deftere yaz."""
    prev = _last_hash()
    payload = dict(row)
    payload["ts"] = time.time()
    payload["prev_hash"] = prev
    body = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    payload["hash"] = hashlib.sha256((prev + body).encode("utf-8")).hexdigest()
    try:
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        with LEDGER.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")
    except OSError:
        pass
    return payload


def summary() -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    try:
        rows = [json.loads(x) for x in
                LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]
    except (OSError, ValueError):
        pass
    return {"ok": True, "records": len(rows),
            "spread_avg_pct": round(float(
                sum(float(r.get("spread_pct", 0)) for r in rows) / len(rows)), 6)
                if rows else 0.0,
            "markout_avg_bps": round(float(
                sum(float(r.get("markout_bps", 0)) for r in rows) / len(rows)), 4)
                if rows else 0.0,
            "order_sent": 0, "verdict": "NO-GO", "live_allowed": False}
