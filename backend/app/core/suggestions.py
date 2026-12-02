# -*- coding: utf-8 -*-
"""Öneri motoru salt-okunur görünümü (Meta ::DEV14). ASLA uygulamaz."""
from __future__ import annotations

from typing import Any

from backend.app.core.decision_audit import snapshot
from backend.app.core.run_history import history


def suggest(limit: int = 100) -> dict[str, Any]:
    hist = history(limit)
    snap = snapshot(limit)
    counts: dict[str, int] = {}
    for d in snap.get("decisions", []):
        k = str(d.get("reason_code") or "bilinmeyen")
        counts[k] = counts.get(k, 0) + 1
    text = " ".join(counts).lower()
    nets = [float(p["net"]) for p in hist.get("points", [])
            if isinstance(p.get("net"), (int, float))]
    out: list[dict[str, Any]] = []
    if "hodl" in text:
        out.append({"code": "gozden_gecir_grid_araligi",
                    "title": "Grid aralığı ve maliyet eşiğini gözden geçir"})
    if "net" in text or "maliyet" in text or (nets and sum(nets) <= 0):
        out.append({"code": "azalt_turnover",
                    "title": "İşlem sıklığını / turnover'ı azaltmayı değerlendir"})
    if "edge" in text or "kanıt" in text:
        out.append({"code": "edge_kanitini_yenile",
                    "title": "Edge kanıtını yeni walk-forward run ile yenile"})
    if not out:
        out.append({"code": "veri_topla",
                    "title": "Daha fazla karar kaydı topla"})
    for s in out[:3]:
        s.update({"applied": False, "live_allowed": False})
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "suggestions": out[:3], "applied_any": False}
