# -*- coding: utf-8 -*-
"""Meta ::DEV9 + Gemini — bayat komut TTL + replay guard.

Kopuk cihaz yeniden bağlanınca kuyruktaki ESKİ komutlar oynatılmamalı:
pazar koşulları değişmiştir. Ayrıca aynı client_order_id iki kez gelirse
yan etki (fan-out / state mutation) TEK kez oluşur; ikincisi reddedilir.

MEMORY_GUARD süreç içi; Redis SET NX EX üretim eşdeğeri `RedisIdempotencyStore`
ile aynı sözleşmeyi kullanır. Canlı emir YOK, NO-GO korunur.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from backend.app.core.idempotency import MemoryIdempotencyStore

DEFAULT_TTL_SEC = 120.0


def parse_epoch(value: Any) -> float | None:
    """ISO-8601 veya epoch (sn/ms/µs) değerinden epoch saniyesi."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        v = float(value)
        if v > 1e14:       # mikrosaniye
            return v / 1e6
        if v > 1e11:       # milisaniye
            return v / 1e3
        return v           # saniye
    text = str(value).strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        pass
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except (ValueError, TypeError):
        return None


def age_sec(msg: dict[str, Any], *, now: float | None = None) -> float | None:
    """Komutun yaşı (saniye). Zaman damgası yoksa None (taze kabul)."""
    stamp = msg.get("queued_at") or msg.get("queued_epoch") or msg.get("ts")
    born = parse_epoch(stamp)
    if born is None:
        return None
    return max(0.0, (float(now if now is not None else time.time()) - born))


def ttl_check(msg: dict[str, Any], *, now: float | None = None,
              ttl_sec: float = DEFAULT_TTL_SEC) -> dict[str, Any]:
    age = age_sec(msg, now=now)
    expired = age is not None and age > float(ttl_sec)
    return {"ok": not expired, "expired": expired,
            "age_sec": None if age is None else round(age, 3),
            "ttl_sec": float(ttl_sec),
            "reason": "bayat_komut" if expired else "",
            "live_allowed": False}


class CommandReplayGuard:
    """TTL + tek seferlik client_order_id (duplicate) koruması."""

    def __init__(self, *, ttl_sec: float = DEFAULT_TTL_SEC,
                 store: Any = None) -> None:
        self.ttl_sec = float(ttl_sec)
        self.store = store if store is not None else MemoryIdempotencyStore()

    async def guard(self, msg: dict[str, Any], *,
                    now: float | None = None) -> dict[str, Any]:
        t = ttl_check(msg, now=now, ttl_sec=self.ttl_sec)
        if t["expired"]:
            return {"ok": False, "accepted": False, "expired": True,
                    "reason": "bayat_komut", "age_sec": t["age_sec"],
                    "live_allowed": False}
        key = str(msg.get("client_order_id") or "").strip()
        if not key:
            # Anahtar yoksa eski davranış korunur (test/uyumluluk).
            return {"ok": True, "accepted": True, "duplicate": False,
                    "expired": False, "reason": "", "live_allowed": False}
        res = await self.store.register(key)
        if not res.get("accepted", False):
            return {"ok": False, "accepted": False, "duplicate": True,
                    "expired": False, "reason": "duplicate_client_order_id",
                    "live_allowed": False}
        return {"ok": True, "accepted": True, "duplicate": False,
                "expired": False, "reason": "", "live_allowed": False}
