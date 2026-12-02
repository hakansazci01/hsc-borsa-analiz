# -*- coding: utf-8 -*-
"""BAKIM MALİYETİ — 55 kontrolün aylık bakım süresi ve sürdürülebilirlik.

Meta ::HATIRLAT47: emeklilik kriteri 'bakım maliyeti > değer' diyor ama maliyet
ölçülmedi. Bu modül tahmini bakım yükünü hesaplar.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

MONTHLY_BUDGET_HOURS = 8.0


def estimate(controls: int, *, minutes_per_control: float = 6.0,
             reviews_per_month: int = 1) -> dict[str, Any]:
    n = int(controls)
    if n < 0 or float(minutes_per_control) < 0 or int(reviews_per_month) < 1:
        return {"ok": False, "reason": "bakim:veri_yok", "live_allowed": False}
    minutes = n * float(minutes_per_control) * int(reviews_per_month)
    hours = minutes / 60.0
    return {"ok": True, "controls": n, "minutes": round(minutes, 1),
            "hours": round(hours, 2), "live_allowed": False}


def sustainability(hours: float, *, budget: float = MONTHLY_BUDGET_HOURS) -> dict[str, Any]:
    h, b = float(hours), float(budget)
    if h < 0 or b <= 0:
        return {"ok": False, "reason": "surdirilebilirlik:veri_yok", "live_allowed": False}
    ratio = h / b
    return {"ok": True, "hours": h, "budget": b, "ratio": round(ratio, 3),
            "sustainable": ratio <= 1.0,
            "level": "düşük" if ratio <= 0.5 else "orta" if ratio <= 1 else "yüksek",
            "live_allowed": False}


def audit(controls: int = 55) -> dict[str, Any]:
    e = estimate(controls)
    if not e["ok"]:
        return {"ok": False, "reason": "bakim_audit:veri_yok", "live_allowed": False}
    s = sustainability(e["hours"])
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "hours": e["hours"], "ratio": s["ratio"],
            "sustainable": s["sustainable"], "level": s["level"],
            "reason": ("bakım maliyeti emeklilik kararını besler; "
                       "karar vermez, NO-GO korunur"),
            "live_allowed": False}
