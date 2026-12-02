# -*- coding: utf-8 -*-
"""Haftalık özet salt-okunur görünümü (Meta ::DEV22). NO-GO korunur."""
from __future__ import annotations

import time
from collections import Counter
from typing import Any

from backend.app.core.decision_audit import snapshot
from backend.app.core.portfolio import snapshot as portfolio_snapshot
from backend.app.core.risk_metrics import metrics as risk_metrics

WINDOW_SEC = 7 * 24 * 3600


def summary(limit: int = 500) -> dict[str, Any]:
    rows = snapshot(limit).get("decisions", [])
    now = time.time()
    window = [r for r in rows
              if isinstance(r.get("ts"), (int, float))
              and now - float(r["ts"]) <= WINDOW_SEC]
    nets = [float(r["net"]) for r in window
            if isinstance(r.get("net"), (int, float))]
    reasons = Counter(str(r.get("reason_code") or "bilinmeyen")[:80]
                      for r in window)
    port = portfolio_snapshot()
    by = port.get("by_symbol", []) if port.get("ok") else []
    drift = None
    if len(by) >= 2:
        drift = {"leader": by[0]["symbol"],
                 "gap": round(float(by[0]["net"]) - float(by[-1]["net"]), 4)}
    flags = []
    r = risk_metrics(limit)
    if r.get("max_drawdown", 0) > 50:
        flags.append("yuksek_drawdown")
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "window_days": 7, "decisions": len(window),
            "net_total": round(sum(nets), 4) if nets else None,
            "top_reasons": [{"reason": x, "count": c}
                            for x, c in reasons.most_common(5)],
            "symbol_drift": drift, "risk_flags": flags}
