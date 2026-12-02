# -*- coding: utf-8 -*-
"""ÜCRET DUYARLILIĞI — maker/taker, BNB indirimi, VIP kademeleri, sıfır ücret sınırı.

Meta ::HATIRLAT2: maliyet ana katil; ücret sıfıra inse bile grid kâra geçiyor mu?
Sınırı ölçmeden NO-GO eksik kalır.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any

# Binance Regular spot: maker=taker=%0,10 (resmi). BNB indirimi ve VIP kademeleri
# temkinli üst sınırlar;实证研究 değil, duyarlılık parametreleridir.
FEE_TIERS: dict[str, float] = {
    "taker_0.10%": 0.0010,
    "maker_0.10%": 0.0010,
    "BNB_25%_indirim": 0.00075,
    "VIP_0.04%": 0.0004,
    "VIP_0.02%": 0.0002,
    "sifir_ucret": 0.0,
}


def _fin(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def round_trip_bps(commission_pct: float, spread_bps: float = 10.0,
                   slippage_bps: float = 10.0) -> float:
    """2×komisyon + spread + 2×kayma (bp)."""
    return 2.0 * float(commission_pct) * 10000.0 + float(spread_bps) + 2.0 * float(slippage_bps)


def net_at_fee(gross_bps: float, commission_pct: float, *,
               spread_bps: float = 10.0, slippage_bps: float = 10.0,
               drift_bps: float = -0.8) -> dict[str, Any]:
    """Tek işlem için maliyet-sonrası NET."""
    g = _fin(gross_bps)
    if g is None:
        return {"ok": False, "reason": "ucret:veri_yok", "live_allowed": False}
    cost = round_trip_bps(commission_pct, spread_bps, slippage_bps)
    net = g - cost + float(drift_bps)
    return {"ok": True, "gross_bps": g, "cost_bps": round(cost, 4),
            "net_bps": round(net, 4), "profitable": net > 0,
            "live_allowed": False}


def breakeven_commission(gross_bps: float, *, spread_bps: float = 10.0,
                         slippage_bps: float = 10.0,
                         drift_bps: float = -0.8) -> dict[str, Any]:
    """NET=0 yapan komisyon oranı. ≤0 ise sıfır ücrette bile kayıp var."""
    g = _fin(gross_bps)
    if g is None:
        return {"ok": False, "reason": "denge:veri_yok", "live_allowed": False}
    # g − (2·c·10000 + spread + 2·slip) + drift = 0
    c = (g - float(spread_bps) - 2.0 * float(slippage_bps) + float(drift_bps)) / 20000.0
    return {"ok": True, "breakeven_commission_pct": round(c, 8),
            "breakeven_bps": round(c * 10000.0, 4),
            "zero_fee_loses": c <= 0,
            "note": "c<=0 ise ücret indirimi NO-GO'yu kırmaz",
            "live_allowed": False}


def tier_sweep(gross_bps: float, *, spread_bps: float = 10.0,
               slippage_bps: float = 10.0, drift_bps: float = -0.8) -> dict[str, Any]:
    """Tüm ücret kademelerinde net — ilk kara geçen kademeyi bul."""
    rows = []
    for name, comm in FEE_TIERS.items():
        r = net_at_fee(gross_bps, comm, spread_bps=spread_bps,
                       slippage_bps=slippage_bps, drift_bps=drift_bps)
        rows.append({"tier": name, "commission_pct": comm,
                     "net_bps": r["net_bps"], "profitable": r["profitable"]})
    first_profit = next((r["tier"] for r in rows if r["profitable"]), None)
    return {"ok": True, "rows": rows, "first_profitable_tier": first_profit,
            "live_allowed": False}


def audit(gross_pnl: float, fills: int, capital: float, *,
          spread_bps: float = 10.0, slippage_bps: float = 10.0,
          drift_bps: float = -0.8) -> dict[str, Any]:
    """Gerçek grid sonucundan işlem başına brüt bp türet, sınırı ölç."""
    gpnl, n, cap = _fin(gross_pnl), int(fills), _fin(capital)
    if gpnl is None or n < 1 or cap is None or cap <= 0:
        return {"ok": False, "reason": "ucret_audit:veri_yok", "live_allowed": False}
    gross_bps = (gpnl / cap) * 10000.0 / n
    be = breakeven_commission(gross_bps, spread_bps=spread_bps,
                              slippage_bps=slippage_bps, drift_bps=drift_bps)
    sweep = tier_sweep(gross_bps, spread_bps=spread_bps,
                       slippage_bps=slippage_bps, drift_bps=drift_bps)
    robust = bool(be["zero_fee_loses"])
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "gross_bps_per_trade": round(gross_bps, 4),
            "breakeven_commission_pct": be["breakeven_commission_pct"],
            "zero_fee_loses": robust,
            "first_profitable_tier": sweep["first_profitable_tier"],
            "rows": sweep["rows"],
            "reason": ("sıfır ücrette bile brüt negatifse NO-GO ücret indirimine "
                       "bağlı değildir; brüt pozitif olsa bile tek başına GO değil"),
            "live_allowed": False}
