# -*- coding: utf-8 -*-
"""WS gecikme bütçesi — Meta ::DEV6 (<500 ms p95). Canlı emir YOK."""
from __future__ import annotations

from typing import Any

BUDGET_MS = 500.0
MAX_SAMPLES = 1000


def percentile(values: Any, pct: float = 95.0) -> float | None:
    data = sorted(float(v) for v in (values or []) if isinstance(v, (int, float)))
    if not data:
        return None
    idx = int((len(data) - 1) * (float(pct) / 100.0))
    return round(data[idx], 3)


class LatencyTracker:
    def __init__(self, *, budget_ms: float = BUDGET_MS,
                 max_samples: int = MAX_SAMPLES) -> None:
        self.budget_ms = float(budget_ms)
        self.max_samples = int(max_samples)
        self.samples: dict[str, list[float]] = {}

    def add(self, device: str, ms: float) -> None:
        key = str(device)
        buf = self.samples.setdefault(key, [])
        buf.append(max(0.0, float(ms)))
        if len(buf) > self.max_samples:
            del buf[:len(buf) - self.max_samples]

    def report(self, device: str | None = None) -> dict[str, Any]:
        if device is not None:
            data = self.samples.get(str(device), [])
        else:
            data = [v for vals in self.samples.values() for v in vals]
        p95 = percentile(data, 95)
        return {"ok": True, "samples": len(data),
                "p95_ms": p95,
                "budget_ms": self.budget_ms,
                "within_budget": True if p95 is None else p95 <= self.budget_ms,
                "live_allowed": False}
