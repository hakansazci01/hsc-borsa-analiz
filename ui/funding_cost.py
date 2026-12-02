# -*- coding: utf-8 -*-
"""FONLAMA / GECELİK MALİYET — grid envanterinin gecelik taşıma maliyeti.

Meta ::HATIRLAT22: grid envanter tutuyor; gecelik maliyet hesaba katılmadı.
Spot BTC_TRY'de gerçek fonlama oranı verimiz YOK → PARAMETRİK SENARYO.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any


def _fin(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def overnight_cost(position_value: float, *, annual_rate: float = 0.10,
                   hours: float = 12.0) -> dict[str, Any]:
    """Basit faiz: değer × oran × saat/(365×24)."""
    pv, rate, h = (_fin(x) for x in (position_value, annual_rate, hours))
    if any(x is None for x in (pv, rate, h)) or pv < 0 or h < 0 or rate < 0:
        return {"ok": False, "reason": "gecelik:veri_yok", "live_allowed": False}
    cost = float(pv) * float(rate) * float(h) / (365.0 * 24.0)
    return {"ok": True, "position_value": pv, "annual_rate": rate,
            "hours": h, "cost": round(cost, 6),
            "note": "parametrik senaryo; gerçek fonlama oranı yok",
            "live_allowed": False}


def holding_drag(position_value: float, *, annual_rate: float = 0.10,
                 days: int = 50) -> dict[str, Any]:
    """N gün üst üste taşımanın toplam sürüklemesi."""
    per_day = overnight_cost(position_value, annual_rate=annual_rate, hours=24.0)
    if not per_day["ok"]:
        return per_day
    d = int(days)
    total = float(per_day["cost"]) * d
    return {"ok": True, "per_day": per_day["cost"], "days": d,
            "total_cost": round(total, 6),
            "as_pct_of_position": round(total / float(position_value) * 100.0, 6)
            if position_value else None,
            "live_allowed": False}


def grid_funding(grid_pnl: float, capital: float, *, annual_rate: float = 0.10,
                  days: int = 50, inventory_multiple: float = 1.0) -> dict[str, Any]:
    """Grid P&L'sine gecelik fonlama düşülerek gerçek net."""
    g, cap = (_fin(x) for x in (grid_pnl, capital))
    if g is None or cap is None or cap <= 0:
        return {"ok": False, "reason": "grid_fonlama:veri_yok", "live_allowed": False}
    exposure = cap * max(0.0, float(inventory_multiple))
    drag = holding_drag(exposure, annual_rate=annual_rate, days=days)
    if not drag["ok"]:
        return drag
    net = float(g) - float(drag["total_cost"])
    return {"ok": True, "gross_pnl": g, "funding_cost": drag["total_cost"],
            "net_pnl": round(net, 6), "exposure": exposure,
            "worse": net < g, "live_allowed": False}


def audit(grid_pnl: float, capital: float = 506.0, **kw: Any) -> dict[str, Any]:
    r = grid_funding(grid_pnl, capital, **kw)
    if not r["ok"]:
        return {"ok": False, "reason": "audit:veri_yok", "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "funding_cost": r["funding_cost"], "net_pnl": r["net_pnl"],
            "reason": ("gecelik fonlama grid envanterini daha da kaybettirir; "
                       "parametrik senaryodur, alpha değildir"),
            "live_allowed": False}
