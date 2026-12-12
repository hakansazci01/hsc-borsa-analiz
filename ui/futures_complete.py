"""FUTURES TAMAMLIĞI — funding, liquidation price, margin mode (P1).

Perpetual futures için funding maliyeti, tasfiye fiyatı, isolated/cross margin.
Emir göndermez.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, go=False sabit.
"""

from __future__ import annotations

from typing import Any


def funding_cost(notional: float, funding_rate: float, periods: int = 1) -> dict[str, Any]:
    try:
        n = float(notional); fr = float(funding_rate); p = int(periods)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "gecersiz_parametre", "live_allowed": False}
    if n <= 0:
        return {"ok": False, "reason": "notional_pozitif_olmali", "live_allowed": False}
    total = n * fr * p
    return {"ok": True, "notional": n, "funding_rate": fr, "periods": p,
            "total_funding": round(total, 6), "live_allowed": False, "go": False}


def liquidation_price(entry: float, leverage: float, side: str,
                      maintenance_margin: float = 0.005) -> dict[str, Any]:
    try:
        e = float(entry); lev = float(leverage); mm = float(maintenance_margin)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "gecersiz_parametre", "live_allowed": False}
    if e <= 0 or lev <= 0:
        return {"ok": False, "reason": "pozitif_olmali", "live_allowed": False}
    side_u = str(side or "").upper()
    if side_u == "LONG":
        liq = e * (1 - 1 / lev + mm)
    elif side_u == "SHORT":
        liq = e * (1 + 1 / lev - mm)
    else:
        return {"ok": False, "reason": "gecersiz_side", "live_allowed": False}
    return {"ok": True, "side": side_u, "entry": e, "leverage": lev,
            "maintenance_margin": mm, "liquidation_price": round(liq, 6),
            "live_allowed": False, "go": False}


def margin_mode(mode: str) -> dict[str, Any]:
    m = str(mode or "").lower()
    if m not in ("isolated", "cross"):
        return {"ok": False, "reason": "gecersiz_mod", "live_allowed": False}
    return {"ok": True, "mode": m, "live_allowed": False, "go": False}


__all__ = ["funding_cost", "liquidation_price", "margin_mode"]
