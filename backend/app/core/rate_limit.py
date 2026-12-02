# -*- coding: utf-8 -*-
"""ORK-5 — Binance TR API weight/rate-limit bütçesi (Anayasa Bölüm 3).

429 → 418 IP ban (2 dk → 3 gün)Riskini önler: X-MBX-USED-WEIGHT her istekte
okunur; %80'de yavaşlat, %90'da durdur. Emir sayısı ayrı token bucket.
Gerçek emir YOK, paper-only.
"""
from __future__ import annotations

import time
from typing import Any

WEIGHT_PER_MIN = 6000
SLOW_AT = 0.80
STOP_AT = 0.90
ORDER_LIMIT = 100
ORDER_WINDOW_SEC = 10.0


class WeightBudget:
    def __init__(self, *, limit: int = WEIGHT_PER_MIN,
                 slow_at: float = SLOW_AT, stop_at: float = STOP_AT) -> None:
        self.limit = int(limit)
        self.slow_at = float(slow_at)
        self.stop_at = float(stop_at)
        self.used = 0
        self.window_start = time.monotonic()
        self.last_header: int | None = None

    def _rotate(self) -> None:
        if time.monotonic() - self.window_start >= 60.0:
            self.used = 0
            self.window_start = time.monotonic()

    def observe_header(self, used_weight: Any) -> dict[str, Any]:
        """X-MBX-USED-WEIGHT değerini kaydet (yalnızca sayı, secret YOK)."""
        try:
            value = int(str(used_weight).strip())
        except (TypeError, ValueError):
            return {"ok": False, "reason": "weight_bosuk", "live_allowed": False}
        self._rotate()
        self.last_header = max(0, value)
        self.used = self.last_header
        return self.status()

    def consume(self, weight: int = 1) -> dict[str, Any]:
        self._rotate()
        self.used += max(0, int(weight))
        return self.status()

    def status(self) -> dict[str, Any]:
        self._rotate()
        ratio = self.used / float(self.limit) if self.limit else 1.0
        if ratio >= self.stop_at:
            action = "dur"
        elif ratio >= self.slow_at:
            action = "yavaslat"
        else:
            action = "devam"
        return {"ok": True, "used": self.used, "limit": self.limit,
                "ratio": round(ratio, 4), "action": action,
                "live_allowed": False}


class OrderRateBucket:
    """Emir başına token bucket — ORDERS 100 / 10 sn."""

    def __init__(self, *, limit: int = ORDER_LIMIT,
                 window_sec: float = ORDER_WINDOW_SEC) -> None:
        self.limit = int(limit)
        self.window_sec = float(window_sec)
        self.ts: list[float] = []

    def allow(self, *, now: Any = None) -> dict[str, Any]:
        current = float(now) if now is not None else time.monotonic()
        self.ts = [t for t in self.ts if current - t < self.window_sec]
        if len(self.ts) >= self.limit:
            return {"ok": True, "allowed": False, "reason": "rate_limit",
                    "remaining": 0, "live_allowed": False}
        self.ts.append(current)
        return {"ok": True, "allowed": True,
                "remaining": self.limit - len(self.ts), "live_allowed": False}
