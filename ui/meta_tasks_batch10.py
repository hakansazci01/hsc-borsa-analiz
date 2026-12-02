"""META 10. PARTİ — göreceli performans, koruma, stres, özet (salt okunur).

1) Göreceli performans: düşüş piyasasında grid vs HODL yan yana.
2) Sermaye koruma: en büyük düşüş (max DD).
3) BTC %50 düşerse sistem ne yapar — stres testi.
4) Son kullanım kılavuzu güncelleme + test.
5) Tek sayfalık sistem özeti: sadece durum, net, ne yapılacak.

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


def relative_performance(grid_net_pct: Any, hodl_pct: Any, bear: bool = True) -> dict[str, Any]:
    g, h = _finite(grid_net_pct), _finite(hodl_pct)
    if g is None or h is None:
        return {"ok": False, "reason": "relative:veri_yok", "live_allowed": False}
    return {
        "ok": True, "market": "düşüş" if bear else "yatay/boğa",
        "grid_net_pct": g, "hodl_pct": h,
        "excess_pct": round(g - h, 6),
        "grid_better": bool(g > h),
        "absolute_profit": bool(g > 0),
        "verdict": "NO-GO" if g <= 0 else "GO-ADAYI",
        "live_allowed": False,
    }


def capital_preservation(equity: Any) -> dict[str, Any]:
    if not isinstance(equity, (list, tuple)) or len(equity) < 2:
        return {"ok": False, "max_dd_pct": None, "reason": "dd:veri_yok",
                "live_allowed": False}
    vals = []
    for v in equity:
        f = _finite(v)
        if f is None:
            return {"ok": False, "max_dd_pct": None, "reason": "dd:bozuk_veri",
                    "live_allowed": False}
        vals.append(f)
    peak, worst = vals[0], 0.0
    for v in vals:
        peak = max(peak, v)
        if peak > 0:
            worst = min(worst, (v - peak) / peak * 100.0)
    return {"ok": True, "max_dd_pct": round(worst, 6),
            "preserved": worst > -10.0, "live_allowed": False}


def stress_btc_drop(drop_pct: Any, balance_try: Any, open_positions: Any) -> dict[str, Any]:
    drop, bal = _finite(drop_pct), _finite(balance_try)
    n = open_positions if isinstance(open_positions, int) else None
    if drop is None or bal is None or n is None or n < 0:
        return {"ok": False, "state": "DURAKLAT", "reason": "stress:veri_yok",
                "live_allowed": False}
    severe = bool(drop >= 50.0)
    return {
        "ok": True, "drop_pct": drop,
        "state": "KAPAT" if severe else "DURAKLAT",
        "new_layers_allowed": False,
        "close_all": severe,
        "positions": n,
        "reason": "stress:BTC%50_dususu -> KAPAT, yeni kademe YOK" if severe
                  else "stress:DURAKLAT, yeni kademe YOK",
        "live_allowed": False,
    }


def guide_updated(has_duraklat: bool, has_no_go: bool, pages: Any) -> dict[str, Any]:
    ok = bool(has_duraklat and has_no_go and _finite(pages) == 1)
    return {"ok": True, "updated": ok, "pages": 1,
            "reason": "" if ok else "kilavuz:eksik", "live_allowed": False}


def system_summary(state: str, net_pct: Any, next_action: str) -> dict[str, Any]:
    return {
        "durum": str(state or "DURAKLAT").strip().upper()[:20],
        "net": f"{_finite(net_pct):.4f}%" if _finite(net_pct) is not None else "—",
        "ne_yapilacak": str(next_action or "Hiçbir şey — canlı kapalı")[:200],
        "fields": 3, "live_allowed": False,
    }
