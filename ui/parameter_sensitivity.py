# -*- coding: utf-8 -*-
"""PARAMETRE DUYARLILIĞI — grid aralığı/seviye sayısı NO-GO'yu değiştirir mi?

Meta ::HATIRLAT5: NO-GO parametre seçiminden mi yoksa stratejiden mi?
Duyarlılık sweep'i olmadan bu ayrım yapılamaz.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any

from ui import grid_attribution as ga


def sweep_grid(close: Any, high: Any, low: Any, regimes: Any, *,
               spacings: Any = (0.005, 0.01, 0.02, 0.03, 0.05),
               level_counts: Any = (2, 3, 4, 6),
               capital: float = 506.0) -> dict[str, Any]:
    """Grid aralığı × seviye sayısı kombinasyonlarında P&L."""
    rows = []
    for sp in spacings:
        s = float(sp)
        if s <= 0 or s >= 0.5:
            continue
        for k in level_counts:
            kk = int(k)
            levels = [s * (i + 1) for i in range(kk)]
            sim = ga.simulate_grid(close, high, low, regimes, levels=levels,
                                   capital=capital)
            if not sim["ok"]:
                continue
            rows.append({"spacing": round(s, 4), "levels": kk,
                         "pnl": sim["total_pnl"], "fills": sim["fills"],
                         "fees": sim["fees"]})
    if not rows:
        return {"ok": False, "reason": "sweep:veri_yok", "live_allowed": False}
    best = max(rows, key=lambda r: r["pnl"])
    worst = min(rows, key=lambda r: r["pnl"])
    positive = [r for r in rows if r["pnl"] > 0]
    return {"ok": True, "rows": rows, "n_combos": len(rows),
            "best": best, "worst": worst,
            "n_positive": len(positive),
            "positive_share": round(len(positive) / len(rows), 6),
            "all_negative": not positive,
            "live_allowed": False}


def stability(rows: Any) -> dict[str, Any]:
    """P&L işaretinin parametrelere bağlı olup olmadığı."""
    if not rows:
        return {"ok": False, "reason": "stabilite:veri_yok", "live_allowed": False}
    vals = [float(r.get("pnl", 0)) for r in rows]
    signs = [1 if v > 0 else (-1 if v < 0 else 0) for v in vals]
    flips = sum(1 for a, b in zip(signs, signs[1:]) if a != b and a != 0 and b != 0)
    spread = max(vals) - min(vals)
    return {"ok": True, "n": len(vals), "sign_flips": flips,
            "pnl_spread": round(spread, 4),
            "stable_negative": all(v <= 0 for v in vals),
            "live_allowed": False}


def audit(close: Any, high: Any, low: Any, regimes: Any) -> dict[str, Any]:
    """Tüm kombinasyonlar negatifse NO-GO strateji seviyesindedir."""
    s = sweep_grid(close, high, low, regimes)
    if not s["ok"]:
        return {"ok": False, "reason": "param_audit:veri_yok", "live_allowed": False}
    st = stability(s["rows"])
    strategy_level = bool(s["all_negative"])
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "n_combos": s["n_combos"],
            "best_pnl": s["best"]["pnl"], "worst_pnl": s["worst"]["pnl"],
            "best_params": f"{s['best']['spacing']}/{s['best']['levels']}",
            "positive_share": s["positive_share"],
            "strategy_level": strategy_level,
            "sign_flips": st["sign_flips"],
            "reason": ("tüm grid parametreleri negatifse sorun parametre değil "
                       "stratejidir; tek bir iyi kombinasyon GO kanıtı değildir"),
            "live_allowed": False}
