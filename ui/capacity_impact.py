"""KAPASİTE / PİYASA ETKİSİ — kare-kök etki yasası (araştırma kaynaklı).

Kaynaklar:
- Toth vd. (2011), Bouchaud — MI(Q) = Y·σ·(Q/V)^δ, δ≈0,5
- Bitcoin 1M metaorder analizi (2015): Y≈0,9, δ≈0,5 (4 decade boyunca)
- Almgren et al. (2005): kalıcı etki lineer, geçici etki ~3/5 güç
- quants.wiki: kapasite = alpha'yı yiyen Q/V; Q/V=(A/(Y·σ))²

Bu modül küçük sermayenin (₺506) piyasa etkisini ölçer — sorunun kapasite
olmadığını, edge olduğunu kanıtlamak için.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any

Y_BITCOIN = 0.9
DELTA = 0.5


def _finite(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def square_root_impact(order_notional: Any, daily_volume_notional: Any,
                       daily_vol_pct: Any, Y: float = Y_BITCOIN,
                       delta: float = DELTA) -> dict[str, Any]:
    """MI = Y·σ·(Q/V)^delta — yüzde cinsinden geçici piyasa etkisi."""
    q, v, s = (_finite(x) for x in (order_notional, daily_volume_notional, daily_vol_pct))
    if q is None or v is None or s is None or q < 0 or v <= 0 or s < 0:
        return {"ok": False, "reason": "impact:veri_yok", "live_allowed": False}
    part = q / v
    impact_pct = Y * s * (part ** delta)
    return {"ok": True, "participation": round(part, 8),
            "impact_pct": round(impact_pct, 8),
            "impact_bps": round(impact_pct * 100, 4),
            "Y": Y, "delta": delta,
            "note": "küçük Q/V -> etki ~0; sorun kapasite değil",
            "live_allowed": False}


def capacity_limit(alpha_bps: Any, daily_vol_pct: Any, Y: float = Y_BITCOIN) -> dict[str, Any]:
    """Alpha'yı yiyen katılım oranı: Q/V = (A/(Y·sigma))^2."""
    a, s = _finite(alpha_bps), _finite(daily_vol_pct)
    if a is None or s is None or a <= 0 or s <= 0:
        return {"ok": False, "reason": "capacity:veri_yok", "live_allowed": False}
    alpha_pct = a / 100.0
    qv = (alpha_pct / (Y * s)) ** 2
    return {"ok": True, "alpha_bps": a, "daily_vol_pct": s,
            "max_participation": round(qv, 8),
            "max_participation_pct": round(qv * 100, 4),
            "note": "kapasite alpha'ya kuadratik, etki analizden daha güçlü kaldıraç",
            "live_allowed": False}


def small_capital_check(capital_try: Any, daily_volume_try: Any,
                        daily_vol_pct: Any) -> dict[str, Any]:
    """₺506 için piyasa etkisi ihmal edilebilir mi?"""
    impact = square_root_impact(capital_try, daily_volume_try, daily_vol_pct)
    if not impact["ok"]:
        return {"ok": False, "negligible": False, "reason": "kontrol:veri_yok",
                "live_allowed": False}
    negligible = bool(impact["impact_bps"] < 1.0)  # 1 bp altı ihmal edilebilir
    return {"ok": True, "impact_bps": impact["impact_bps"], "negligible": negligible,
            "conclusion": ("Kapasite sorun değil — eksik olan edge"
                           if negligible else "Piyasa etkisi anlamlı"),
            "live_allowed": False}
