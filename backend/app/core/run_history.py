# -*- coding: utf-8 -*-
"""Run geçmişi salt-okunur görünümü (Meta ::DEV13). NO-GO korunur."""
from __future__ import annotations

from collections import OrderedDict
from typing import Any

from backend.app.core.decision_audit import recent


def history(limit: int = 100) -> dict[str, Any]:
    rows = recent(limit)  # en yeniden eskiye
    points: list[dict[str, Any]] = []
    buckets: OrderedDict[str, dict[str, Any]] = OrderedDict()
    for r in reversed(rows):
        net = r.get("net")
        if isinstance(net, (int, float)) and not isinstance(net, bool):
            points.append({"at": r.get("at"), "net": round(float(net), 4),
                           "reason": str(r.get("reason_code", ""))[:60]})
        day = str(r.get("at", ""))[:10]
        b = buckets.setdefault(day, {"day": day, "count": 0,
                                     "net": 0.0, "reasons": {}})
        b["count"] += 1
        if isinstance(net, (int, float)) and not isinstance(net, bool):
            b["net"] = round(b["net"] + float(net), 4)
        reason = str(r.get("reason_code", ""))[:40]
        b["reasons"][reason] = int(b["reasons"].get(reason, 0)) + 1
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "points": points, "buckets": list(buckets.values()),
            "count": len(points)}
