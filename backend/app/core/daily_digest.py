# -*- coding: utf-8 -*-
"""GÜNÜN ÖZETİ — Meta ::DEV42. Son 24 saat, salt okunur, e-posta YOK."""
from __future__ import annotations

import time
from collections import Counter
from typing import Any

from backend.app.core.decision_audit import snapshot

WINDOW_SEC = 24 * 3600


def digest(limit: int = 500) -> dict[str, Any]:
    rows = snapshot(limit).get("decisions", [])
    now = time.time()
    today = [r for r in rows
             if isinstance(r.get("ts"), (int, float))
             and now - float(r["ts"]) <= WINDOW_SEC]
    nets = [float(r["net"]) for r in today
            if isinstance(r.get("net"), (int, float))]
    reasons = Counter(str(r.get("reason_code") or "bilinmeyen")[:100]
                      for r in today)
    top = reasons.most_common(1)
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "window_hours": 24, "decisions": len(today),
            "nogo_count": sum(1 for r in today
                              if str(r.get("status", "")).upper() == "NO-GO"),
            "net_total": round(sum(nets), 4) if nets else None,
            "top_reason": top[0][0] if top else None,
            "top_reason_count": top[0][1] if top else 0}
