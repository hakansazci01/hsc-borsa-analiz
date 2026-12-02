"""META YENİ 5 GÖREV — ölçüm ve kontrol katmanı (salt okunur, fail-closed).

1) Spread kapısı: spread > 1.2 × medyan ise yeni kademe YOK.
2) Aralık dışı kuralı: fiyat band dışına çıkarsa yeni kademe YOK, pozisyon kuralla kapanır.
3) Gerçek maliyet: reklam edilen fee ile ölçülen kayma dahil gerçek maliyet AYRI gösterilir.
4) HODL aynı sermaye/dönem: grid ve HODL TL karşılaştırması; HODL yenilmezse NO-GO.
5) Ana ekran: sadece DEVAM/DURAKLAT/KAPAT + net kâr + neden.

HARD RULES: emir YOK, ağ YOK, yazma YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any


def _finite(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


# GOREV1 ----------------------------------------------------------------------
def spread_gate_ok(spread_pct: Any, median_pct: Any, multiplier: float = 1.2) -> dict[str, Any]:
    s, med, mult = _finite(spread_pct), _finite(median_pct), _finite(multiplier)
    if s is None or med is None or med <= 0 or mult is None or mult <= 0:
        return {"ok": False, "allowed": False, "reason": "spread:veri_yok",
                "live_allowed": False}
    limit = med * mult
    allowed = bool(s <= limit)
    return {"ok": True, "allowed": allowed, "spread_pct": s,
            "median_pct": med, "limit_pct": round(limit, 8),
            "reason": "" if allowed else "spread:medyanin_1.2_katini_asti",
            "live_allowed": False}


# GOREV2 ----------------------------------------------------------------------
def out_of_range(price: Any, anchor: Any, gap_pct: Any, layers: Any) -> dict[str, Any]:
    p, a, g = _finite(price), _finite(anchor), _finite(gap_pct)
    n = _finite(layers)
    if p is None or a is None or a <= 0 or g is None or g <= 0 or n is None or n < 1:
        return {"ok": False, "outside": True, "new_layer_allowed": False,
                "close_all": True, "reason": "range:veri_yok", "live_allowed": False}
    half = g * n
    lower, upper = a * (1.0 - half), a * (1.0 + half)
    outside = bool(p < lower or p > upper)
    return {
        "ok": True, "outside": outside,
        "new_layer_allowed": not outside,
        "close_all": outside,
        "lower": round(lower, 8), "upper": round(upper, 8),
        "reason": "" if not outside else "range:bant_disi_kural_kapanis",
        "live_allowed": False,
    }


# GOREV3 ----------------------------------------------------------------------
def cost_split(advertised_pct: Any, realized_slippage_pct: Any) -> dict[str, Any]:
    adv, real = _finite(advertised_pct), _finite(realized_slippage_pct)
    if adv is None or real is None or adv < 0 or real < 0:
        return {"ok": False, "reason": "cost:veri_yok", "live_allowed": False}
    total = round(adv + real, 8)
    return {
        "ok": True,
        "advertised_fee_pct": adv,
        "measured_slippage_pct": real,
        "total_real_cost_pct": total,
        "difference_pct": round(total - adv, 8),
        "note": "reklam edilen fee ve ölçülen kayma AYRI gösterilir",
        "live_allowed": False,
    }


# GOREV4 ----------------------------------------------------------------------
def hodl_compare_capital(
    grid_net_pct: Any, hodl_pct: Any, capital_try: Any
) -> dict[str, Any]:
    g, h, cap = _finite(grid_net_pct), _finite(hodl_pct), _finite(capital_try)
    if g is None or h is None or cap is None or cap <= 0:
        return {"ok": False, "verdict": "NO-GO", "reason": "hodl:veri_yok",
                "live_allowed": False}
    grid_try, hodl_try = round(cap * g / 100.0, 2), round(cap * h / 100.0, 2)
    # beats_hodl SADECE HODL karşılaştırmasıdır (Meta GÖREV4); net>0 ayrı kapıdır.
    beats = bool(g > h)
    reasons = []
    if g <= 0:
        reasons.append("net<=0")
    if g <= h:
        reasons.append("HODL yenilemedi")
    return {
        "ok": True, "capital_try": cap,
        "grid_net_pct": g, "hodl_pct": h,
        "grid_net_try": grid_try, "hodl_net_try": hodl_try,
        "difference_try": round(grid_try - hodl_try, 2),
        "beats_hodl": beats,
        "verdict": "GO-ADAYI" if (beats and not reasons) else "NO-GO",
        "reasons": reasons, "live_allowed": False,
    }


# GOREV5 ----------------------------------------------------------------------
def main_screen(state: str, net_pct: Any, reason: str) -> dict[str, Any]:
    s = str(state or "").strip().upper()
    if s not in ("DEVAM", "DURAKLAT", "KAPAT"):
        s = "DURAKLAT"
    net = _finite(net_pct)
    return {
        "durum": s,
        "net_kar": f"{net:.4f}%" if net is not None else "—",
        "neden": str(reason or "—")[:200],
        "live_allowed": False,
    }
