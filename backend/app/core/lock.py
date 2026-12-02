# -*- coding: utf-8 -*-
"""ORK-1 — Sunucu tarafı işlem kilidi (Redis SET NX PX + fencing token).

Anayasa 4.2: kilit alınamazsa bekle/backoff, asla zorla alma; bırakma yalnızca
token eşleşirse; eski fencing token'lı yazım reddedilir. paper-only, emir YOK.
"""
from __future__ import annotations

import asyncio
import time
import uuid
from typing import Any

DEFAULT_TTL_SEC = 5.0

# Token'ı yalnızca sahibi silebilir (Redis Lua ile aynı mantık).
_RELEASE_LUA = (
    "if redis.call('get', KEYS[1]) == ARGV[1] then "
    "return redis.call('del', KEYS[1]) else return 0 end"
)


class MemoryLockBackend:
    """Testsiz/Redis'siz simülasyon için process-içi atomik backend."""

    def __init__(self) -> None:
        self._values: dict[str, tuple[str, float]] = {}
        self._fencing: dict[str, int] = {}

    async def set_nx(self, key: str, token: str, ttl_sec: float) -> bool:
        now = time.monotonic()
        current = self._values.get(key)
        if current and current[1] > now:
            return False
        self._values[key] = (token, now + float(ttl_sec))
        self._fencing[key] = self._fencing.get(key, 0) + 1
        return True

    async def release_if_owner(self, key: str, token: str) -> bool:
        current = self._values.get(key)
        if not current:
            return False
        if current[0] != token:
            return False
        del self._values[key]
        return True

    def fencing(self, key: str) -> int:
        return int(self._fencing.get(key, 0))


class RedisLockBackend:
    """Gerçek Redis 7 backend'i (redis.asyncio)."""

    def __init__(self, client: Any) -> None:
        self.client = client
        self._fencing: dict[str, int] = {}

    async def set_nx(self, key: str, token: str, ttl_sec: float) -> bool:
        ok = await self.client.set(key, token, nx=True,
                                   px=int(float(ttl_sec) * 1000))
        if ok:
            self._fencing[key] = self._fencing.get(key, 0) + 1
        return bool(ok)

    async def release_if_owner(self, key: str, token: str) -> bool:
        result = await self.client.eval(_RELEASE_LUA, 1, key, token)
        return int(result) == 1

    def fencing(self, key: str) -> int:
        return int(self._fencing.get(key, 0))


class DistributedLock:
    def __init__(self, backend: Any = None, *, ttl_sec: float = DEFAULT_TTL_SEC) -> None:
        self.backend = backend if backend is not None else MemoryLockBackend()
        self.ttl_sec = float(ttl_sec)

    @staticmethod
    def key(symbol: str) -> str:
        return f"lock:order:{str(symbol).strip().upper()}"

    async def acquire(self, symbol: str, *, token: str | None = None,
                      retries: int = 0, backoff: float = 0.05) -> dict[str, Any]:
        key = self.key(symbol)
        tok = str(token or uuid.uuid4().hex)
        attempts = 0
        while True:
            attempts += 1
            if await self.backend.set_nx(key, tok, self.ttl_sec):
                return {"ok": True, "token": tok, "key": key,
                        "fencing_token": self.backend.fencing(key),
                        "attempts": attempts, "live_allowed": False}
            if attempts > int(retries):
                return {"ok": False, "reason": "kilit_basarisiz_baska_cihaz",
                        "key": key, "attempts": attempts,
                        "live_allowed": False}
            await asyncio.sleep(float(backoff))

    async def release(self, symbol: str, token: str) -> dict[str, Any]:
        key = self.key(symbol)
        ok = await self.backend.release_if_owner(key, str(token))
        return {"ok": bool(ok), "key": key,
                "reason": "" if ok else "kilit_sahibi_degil",
                "live_allowed": False}
