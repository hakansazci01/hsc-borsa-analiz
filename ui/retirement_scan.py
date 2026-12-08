"""EMEKLİLİK TARAMASI — 53 kontrolden hangisi artık gereksiz?

Meta ::HATIRLAT85: 5 emeklilik kriterine göre tara; değer sürdürülebilir oldu,
şimdi gereksiz kontrol var mı bakılmalı. Yeni görünür kontrol yok.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok. Silme YOK, öneri.
"""

from __future__ import annotations

from typing import Any

from ui import control_merge as cm
from ui import deprecation as dep
from ui import engagement as eg
from ui import trust_measurement as tm

EFFECTIVE = 53


def scan() -> dict[str, Any]:
    views = eg.read_views()
    trust = tm.read()
    view_counts: dict[str, int] = {}
    for r in views:
        k = str(r.get("control", "?"))
        view_counts[k] = view_counts.get(k, 0) + 1
    trust_scores: dict[str, list[int]] = {}
    for r in trust:
        k = str(r.get("control", "?"))
        try:
            trust_scores.setdefault(k, []).append(int(r.get("score", 3)))
        except (TypeError, ValueError):
            continue
    merged = set()
    for g in cm.candidates()["groups"]:
        merged.update(g["members"])

    candidates = []
    for name in sorted(set(view_counts) | set(trust_scores) | merged):
        reasons = []
        n = view_counts.get(name, 0)
        scores = trust_scores.get(name, [])
        if n == 0 and not scores:
            reasons.append(dep.CRITERIA[0])  # 30 gün etkisiz (veri yok)
        if name in merged:
            reasons.append(dep.CRITERIA[1])  # tam birleşme
        if scores and sum(scores) / len(scores) <= 2:
            reasons.append(dep.CRITERIA[3])  # bakım > değer (düşük güven)
        if reasons:
            candidates.append({"control": name, "reasons": reasons,
                               "views": n, "trust": round(sum(scores) / len(scores), 2)
                               if scores else None})
    return {"ok": True, "effective_controls": EFFECTIVE,
            "candidates": candidates, "count": len(candidates),
            "criteria": list(dep.CRITERIA), "live_allowed": False}


def audit() -> dict[str, Any]:
    s = scan()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "candidates": s["count"],
            "top": [c["control"] for c in s["candidates"][:5]],
            "reason": ("emeklilik taraması öneridir; otomatik silme YOK, "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
