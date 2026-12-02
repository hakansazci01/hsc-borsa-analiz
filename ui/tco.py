# -*- coding: utf-8 -*-
"""TOPLAM SAHİP OLMA MALİYETİ — 69 kontrolün zaman + para + risk maliyeti.

Meta ::HATIRLAT61: bakım maliyeti var ama toplam maliyet yok; TCO ölçülmeden
sürdürülebilirlik bilinmez.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok. Parametrik tahmin.
"""

from __future__ import annotations

from typing import Any

HOURLY_TL = 500.0
RISK_TL_PER_CONTROL = 50.0


def estimate(controls: int, *, build_hours: float = 1.5,
             monthly_hours: float = 0.1, months: int = 12,
             infra_tl: float = 0.0) -> dict[str, Any]:
    n = int(controls)
    if n < 0 or float(build_hours) < 0 or float(monthly_hours) < 0 or int(months) < 1:
        return {"ok": False, "reason": "tco:veri_yok", "live_allowed": False}
    build_tl = n * float(build_hours) * HOURLY_TL
    maint_tl = n * float(monthly_hours) * int(months) * HOURLY_TL
    risk_tl = n * RISK_TL_PER_CONTROL
    total = build_tl + maint_tl + risk_tl + float(infra_tl)
    return {"ok": True, "controls": n, "build_tl": round(build_tl, 2),
            "maintenance_tl": round(maint_tl, 2), "risk_tl": round(risk_tl, 2),
            "infra_tl": float(infra_tl), "total_tl": round(total, 2),
            "note": "parametrik tahmin; gerçek muhasebe verisi değil",
            "live_allowed": False}


def audit(controls: int = 69) -> dict[str, Any]:
    e = estimate(controls)
    if not e["ok"]:
        return {"ok": False, "reason": "tco_audit:veri_yok", "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "total_tl": e["total_tl"], "controls": controls,
            "reason": ("TCO sürdürülebilirlik göstergesidir; "
                       "karar vermez, NO-GO korunur"),
            "live_allowed": False}
