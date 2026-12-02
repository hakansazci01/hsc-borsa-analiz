# -*- coding: utf-8 -*-
"""Risk metrikleri salt-okunur görünümü (Meta ::DEV21). NO-GO korunur."""
from __future__ import annotations

import math
from typing import Any

from backend.app.core.decision_audit import recent
from backend.app.core.portfolio import snapshot


def _fin(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v) if math.isfinite(float(v)) else None


def metrics(limit: int = 200) -> dict[str, Any]:
    series = []
    for row in reversed(recent(limit)):
        net = _fin(row.get("net"))
        if net is not None:
            series.append(net)
    peak = cum = dd = 0.0
    for v in series:
        cum += v
        peak = max(peak, cum)
        dd = max(dd, peak - cum)
    vol = None
    if len(series) >= 2:
        mean = sum(series) / len(series)
        vol = round(math.sqrt(sum((x - mean) ** 2 for x in series)
                               / len(series)), 4)
    port = snapshot()
    items = [(str(x["symbol"]), abs(_fin(x.get("net")) or 0.0))
             for x in port.get("by_symbol", [])
             if _fin(x.get("net")) is not None]
    total = sum(v for _, v in items)
    conc = None
    if total > 0 and items:
        sym, val = max(items, key=lambda kv: kv[1])
        conc = {"symbol": sym, "share": round(val / total, 4)}
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "samples": len(series), "max_drawdown": round(dd, 4),
            "volatility": vol, "concentration": conc,
            "net_total": port.get("net_total")}
