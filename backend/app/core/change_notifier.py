# -*- coding: utf-8 -*-
"""Değişim bildirimi salt-okunur görünümü (Meta ::DEV16). Push YOK."""
from __future__ import annotations

from typing import Any

from backend.app.core.decision_audit import snapshot
from backend.app.core.run_history import history

_last: dict[str, Any] | None = None


def detect(limit: int = 100) -> dict[str, Any]:
    global _last
    snap = snapshot(limit)
    hist = history(limit)
    counts: dict[str, int] = {}
    for d in snap.get("decisions", []):
        k = str(d.get("reason_code") or "bilinmeyen")
        counts[k] = counts.get(k, 0) + 1
    top = max(counts, key=counts.get) if counts else "yok"
    nets = [float(p["net"]) for p in hist.get("points", [])
            if isinstance(p.get("net"), (int, float))]
    trend = "veri_yok"
    if len(nets) >= 2:
        trend = "iyilesiyor" if nets[-1] > nets[0] else (
            "bozuluyor" if nets[-1] < nets[0] else "sabit")
    current = {"top_reason": top[:60], "trend": trend,
               "decisions": snap.get("count", 0)}
    changes: list[str] = []
    if _last is not None:
        if _last.get("top_reason") != current["top_reason"]:
            changes.append(f"NO-GO nedeni değişti: {_last.get('top_reason')} → {current['top_reason']}")
        if _last.get("trend") != current["trend"]:
            changes.append(f"Skor eğilimi değişti: {_last.get('trend')} → {trend}")
    _last = current
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "changes": changes, "has_change": bool(changes), "state": current}
