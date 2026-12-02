# -*- coding: utf-8 -*-
"""Adım 1 — TimescaleDB / Redis bağlantı denetimi (fail-closed).

Gerçek servis yoksa/erişilemezse `False` döner, istisna dışarı sızmaz.
Bağlantı bilgisi (DSN/şifre) hiçbir zaman loglanmaz veya döndürülmez.
"""
from __future__ import annotations

from typing import Any

TIMEOUT_SEC = 1.0


async def ping_timescale(dsn: str, *, timeout: float = TIMEOUT_SEC,
                         connector: Any = None) -> bool:
    if not str(dsn or "").strip():
        return False
    try:
        import asyncpg

        connect = connector or asyncpg.connect
        conn = await connect(str(dsn), timeout=float(timeout))
        close = getattr(conn, "close", None)
        if close is not None:
            result = close()
            if hasattr(result, "__await__"):
                await result
        return True
    except Exception:
        return False


async def ping_redis(url: str, *, timeout: float = TIMEOUT_SEC,
                     factory: Any = None) -> bool:
    if not str(url or "").strip():
        return False
    try:
        import redis.asyncio as r

        make = factory or (lambda u: r.from_url(
            u, socket_connect_timeout=float(timeout),
            socket_timeout=float(timeout)))
        client = make(str(url))
        ok = await client.ping()
        aclose = getattr(client, "aclose", None)
        if aclose is not None:
            await aclose()
        return bool(ok)
    except Exception:
        return False
