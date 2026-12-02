# -*- coding: utf-8 -*-
"""HODL vs DCA vs GRID — aynı gerçek maliyetlerle karşılaştırma.

Meta ::HATIRLAT6: 18 kontrol gridin kaybettiğini gösterdi ama basit HODL/DCA
aynı maliyetlerle daha mı iyi ölçülmedi. Karşılaştırma olmadan NO-GO tam kapanmaz.

NOT: HODL/DCA üstünlüğü ALPHA değil, BETA'dır (buy-and-hold). Sistem hâlâ
NO-GO; bu modül yalnızca fırsat maliyetini ölçer.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any

from ui import grid_attribution as ga, fee_sensitivity as fs


def _fin(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def _cost(turnovers: int, commission_pct: float = 0.0010) -> float:
    """turnovers kez işlem → toplam maliyet oranı (payda 1)."""
    per = fs.round_trip_bps(commission_pct) / 10000.0
    return float(turnovers) * per


def hodl(close: Any, capital: float = 506.0, commission_pct: float = 0.0010) -> dict[str, Any]:
    c = [_fin(x) for x in ([] if close is None else close)]
    c = [x for x in c if x is not None and x > 0]
    cap = _fin(capital)
    if len(c) < 10 or cap is None or cap <= 0:
        return {"ok": False, "reason": "hodl:veri_yok", "live_allowed": False}
    gross = cap * (c[-1] / c[0] - 1.0)
    cost = cap * _cost(1, commission_pct)
    return {"ok": True, "gross": round(gross, 4), "cost": round(cost, 4),
            "net": round(gross - cost, 4), "turnovers": 1,
            "live_allowed": False}


def dca(close: Any, capital: float = 506.0, n_entries: int = 12,
        commission_pct: float = 0.0010) -> dict[str, Any]:
    c = [_fin(x) for x in ([] if close is None else close)]
    c = [x for x in c if x is not None and x > 0]
    cap = _fin(capital)
    n = int(n_entries)
    if len(c) < n + 5 or cap is None or cap <= 0 or n < 2:
        return {"ok": False, "reason": "dca:veri_yok", "live_allowed": False}
    step = max(1, len(c) // n)
    idx = [min(len(c) - 1, i * step) for i in range(n)]
    per = cap / n
    units = sum(per / c[i] for i in idx)
    final_value = units * c[-1]
    gross = final_value - cap
    cost = cap * _cost(n, commission_pct)
    return {"ok": True, "gross": round(gross, 4), "cost": round(cost, 4),
            "net": round(gross - cost, 4), "entries": n, "turnovers": n,
            "live_allowed": False}


def compare(close: Any, high: Any, low: Any, regimes: Any,
            capital: float = 506.0) -> dict[str, Any]:
    """Üç stratejiyi aynı sermaye ve maliyetle karşılaştır."""
    h = hodl(close, capital)
    d = dca(close, capital)
    gsim = ga.simulate_grid(close, high, low, regimes, capital=capital)
    grid = {"ok": gsim["ok"],
            "gross": round(gsim["total_pnl"] + gsim["fees"], 4) if gsim["ok"] else None,
            "cost": gsim["fees"] if gsim["ok"] else None,
            "net": gsim["total_pnl"] if gsim["ok"] else None,
            "turnovers": gsim["fills"] if gsim["ok"] else None}
    rows = {k: v for k, v in (("HODL", h), ("DCA", d), ("GRID", grid))}
    valid = {k: v["net"] for k, v in rows.items() if v["ok"] and v.get("net") is not None}
    if not valid:
        return {"ok": False, "reason": "karsilastirma:veri_yok", "live_allowed": False}
    best = max(valid, key=valid.get)
    return {"ok": True, "rows": rows, "best": best, "best_net": valid[best],
            "grid_beats_hodl": bool(valid.get("GRID", -1e18) > valid.get("HODL", -1e18)),
            "live_allowed": False}


def audit(close: Any, high: Any, low: Any, regimes: Any) -> dict[str, Any]:
    c = compare(close, high, low, regimes)
    if not c["ok"]:
        return {"ok": False, "reason": "audit:veri_yok", "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "best": c["best"], "best_net": c["best_net"],
            "grid_beats_hodl": c["grid_beats_hodl"],
            "note": "HODL/DCA üstünlüğü beta'dır, alpha değildir",
            "reason": ("grid basit HODL/DCA'ya yeniliyorsa fırsat maliyeti var; "
                       "HODL üstünlüğü de alpha değil, karar değiştirmez"),
            "live_allowed": False}
