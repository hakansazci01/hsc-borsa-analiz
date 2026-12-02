# -*- coding: utf-8 -*-
"""ORK-1 — Deterministik client_order_id + duplicate koruması.

Anayasa 4.3: aynı id ikinci kez gelirse RED, yeni emir oluşturulmaz, önceki
sonuç döndürülür. Race durumunda DB UNIQUE constraint kazanır (burada atomik
memory/requisite backend). Canlı emir YOK.
"""
from __future__ import annotations

import asyncio
import hashlib
from typing import Any


def client_order_id(user_id: str, symbol: str, side: str, qty: Any,
                    price: Any, strategy_version: str,
                    timestamp_bucket: Any) -> str:
    raw = "|".join(str(x) for x in (user_id, symbol, side, qty, price,
                                    strategy_version, timestamp_bucket))
    return "HSC-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


class MemoryIdempotencyStore:
    def __init__(self) -> None:
        self._seen: dict[str, dict[str, Any]] = {}
        self._lock = asyncio.Lock()

    async def register(self, key: str, result: Any = None) -> dict[str, Any]:
        k = str(key or "")
        if not k:
            return {"ok": False, "reason": "id_yok", "live_allowed": False}
        async with self._lock:
            if k in self._seen:
                return {"ok": True, "accepted": False, "duplicate": True,
                        "result": self._seen[k],
                        "reason": "duplicate_client_order_id",
                        "live_allowed": False}
            rec = {"id": k, "result": result, "live_allowed": False}
            self._seen[k] = rec
            return {"ok": True, "accepted": True, "duplicate": False,
                    "result": rec, "live_allowed": False}


class RedisIdempotencyStore:
    """Redis SET NX ile atomik kayıt (UNIQUE constraint eşdeğeri)."""

    def __init__(self, client: Any, *, ttl_sec: float = 86400.0) -> None:
        self.client = client
        self.ttl_sec = float(ttl_sec)

    async def register(self, key: str, result: Any = None) -> dict[str, Any]:
        k = str(key or "")
        if not k:
            return {"ok": False, "reason": "id_yok", "live_allowed": False}
        stored = "1" if result is None else str(result)[:400]
        ok = await self.client.set(f"idempotency:{k}", stored, nx=True,
                                   ex=int(self.ttl_sec))
        if ok:
            return {"ok": True, "accepted": True, "duplicate": False,
                    "result": {"id": k, "result": result},
                    "live_allowed": False}
        previous = await self.client.get(f"idempotency:{k}")
        return {"ok": True, "accepted": False, "duplicate": True,
                "result": {"id": k, "result": previous},
                "reason": "duplicate_client_order_id", "live_allowed": False}
