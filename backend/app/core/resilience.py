"""SELF-HEALING HATA KURTARMA — Meta ::DEV20 + Gemini.

Exponential backoff + jitter ile yeniden deneme; durum geçişleri
BAGLI → YENIDEN_DENENIYOR → KOPTU. Gerçek emir YOK, secret YOK,
NO-GO korunur. Zaman/rastgelelik enjekte edilebilir (deterministik test).
"""
from __future__ import annotations

import asyncio
import random
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

MAX_ATTEMPTS = 8


class RetryPolicy:
    def __init__(self, *, base_ms: int = 100, cap_ms: int = 30000,
                 max_attempts: int = MAX_ATTEMPTS, jitter: float = 0.25,
                 sleeper: Callable[[float], Awaitable[Any]] | None = None,
                 rng: Any = None) -> None:
        self.base_ms = int(base_ms)
        self.cap_ms = int(cap_ms)
        self.max_attempts = int(max_attempts)
        self.jitter = float(jitter)
        self._sleep = sleeper or (lambda s: asyncio.sleep(s))
        self._rng = rng or random

    def delay_ms(self, attempt: int) -> int:
        exp = min(self.base_ms * (2 ** max(0, int(attempt) - 1)), self.cap_ms)
        span = max(0, int(exp * self.jitter))
        total = int(exp) + int(self._rng.randint(0, span) if span else 0)
        return min(total, self.cap_ms)  # jitter SONRASI da üst sınır


async def retry(fn: Callable[[], Awaitable[dict[str, Any]]],
                policy: RetryPolicy | None = None) -> dict[str, Any]:
    p = policy or RetryPolicy()
    history: list[dict[str, Any]] = []
    for attempt in range(1, p.max_attempts + 1):
        try:
            result = await fn()
        except Exception as exc:
            result = {"ok": False, "reason": type(exc).__name__}
        history.append({"attempt": attempt, "ok": bool(result.get("ok"))})
        if result.get("ok"):
            return {"ok": True, "state": "BAGLI", "attempts": attempt,
                    "result": result, "history": history,
                    "live_allowed": False}
        if attempt < p.max_attempts:
            await p._sleep(p.delay_ms(attempt) / 1000.0)
    return {"ok": False, "state": "KOPTU", "attempts": p.max_attempts,
            "result": {"ok": False, "reason": "yeniden_deneme_tukendi"},
            "history": history, "live_allowed": False}


def state_for(attempt: int, *, ok: bool, closed: bool = False,
              max_attempts: int = MAX_ATTEMPTS) -> str:
    if closed:
        return "KAPALI"
    if ok:
        return "BAGLI"
    return "KOPTU" if int(attempt) >= int(max_attempts) else "YENIDEN_DENENIYOR"
