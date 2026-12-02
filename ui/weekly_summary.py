# -*- coding: utf-8 -*-
"""OTOMATİK HAFTALIK ÖZET — Meta ::DEV22 + Gemini.

Son 7 günün NET'i, NO-GO neden sayıları, sembol sapması ve risk uyarıları
tek sayfada. Canlı push YOK, taleple/sabit periyotta hesaplanır.
Salt okunur, emir YOK, secret YOK, NO-GO korunur.
"""
from __future__ import annotations

import time
from collections import Counter
from typing import Any

from ui import decision_audit as da, portfolio as pf, risk_metrics as rm, run_history as rh

WINDOW_SEC = 7 * 24 * 3600


def _finite(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    x = float(v)
    return x if x == x and abs(x) != float("inf") else None


def summary(*, now: float | None = None) -> dict[str, Any]:
    ts = float(now if now is not None else time.time())
    rows = da.recent(1000)
    window = [r for r in rows
              if _finite(r.get("ts")) is not None
              and ts - float(r["ts"]) <= WINDOW_SEC]
    nets = [_finite(r.get("net")) for r in window]
    nets = [n for n in nets if n is not None]
    reasons = Counter(str(r.get("reason_code", "bilinmeyen"))[:80]
                      for r in window)
    devices = Counter(str(r.get("device", "bilinmeyen")) for r in window)

    port = pf.aggregate()
    drift = None
    if port.get("ok"):
        by = port.get("by_symbol", [])
        if len(by) >= 2:
            drift = {"leader": by[0]["symbol"],
                     "gap": round(float(by[0]["net"]) - float(by[-1]["net"]), 4)}

    risk = rm.metrics()
    flags = [f for f in risk.get("risk_flags", []) if f]
    return {"ok": True, "verdict": "NO-GO", "go": False,
            "window_days": 7, "decisions": len(window),
            "net_total": round(sum(nets), 4) if nets else None,
            "net_avg": round(sum(nets) / len(nets), 4) if nets else None,
            "top_reasons": [{"reason": r, "count": c}
                            for r, c in reasons.most_common(5)],
            "devices": dict(devices),
            "symbol_drift": drift,
            "risk_flags": flags,
            "live_allowed": False,
            "reason": ("haftalık özet kanıttır, GO kanıtı değildir")}


def audit() -> dict[str, Any]:
    s = summary()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "decisions": s["decisions"], "risk_flags": s["risk_flags"],
            "live_allowed": False}
