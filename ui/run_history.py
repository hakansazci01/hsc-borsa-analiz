# -*- coding: utf-8 -*-
"""RUN GEÇMİŞİ GRAFİĞİ — Meta ::DEV13 + Gemini.

Karar izindeki maliyet SONRASI NET değerleri zaman ekseninde ve NO-GO nedenleri
gün bazında kümelenir. Salt okunur, GO kanıtı DEĞİLDİR, NO-GO korunur.
"""
from __future__ import annotations

from collections import OrderedDict
from typing import Any

from ui import decision_audit as da


def _finite(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


def series(limit: int = 200) -> dict[str, Any]:
    rows = da.recent(limit)  # en yeniden eskiye
    points: list[dict[str, Any]] = []
    buckets: OrderedDict[str, dict[str, Any]] = OrderedDict()
    for r in reversed(rows):  # grafiğin x ekseni eskiden yeniye
        net = _finite(r.get("net"))
        if net is not None:
            points.append({"at": r.get("at"), "net": round(net, 4),
                           "reason": str(r.get("reason_code", ""))[:60]})
        day = str(r.get("at", ""))[:10]
        b = buckets.setdefault(day, {"day": day, "count": 0,
                                     "net": 0.0, "reasons": {}})
        b["count"] += 1
        if net is not None:
            b["net"] = round(b["net"] + net, 4)
        reason = str(r.get("reason_code", ""))[:40]
        b["reasons"][reason] = int(b["reasons"].get(reason, 0)) + 1

    trend = "veri_yok"
    if len(points) >= 2:
        first, last = points[0]["net"], points[-1]["net"]
        trend = "iyilesiyor" if last > first else ("bozuluyor" if last < first else "sabit")
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "points": points, "buckets": list(buckets.values()),
            "count": len(points), "trend": trend,
            "reason": ("eğilim grafiği kanıttır; GO kanıtı değildir")}


def audit() -> dict[str, Any]:
    s = series()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "points": s["count"], "trend": s["trend"],
            "live_allowed": False}
