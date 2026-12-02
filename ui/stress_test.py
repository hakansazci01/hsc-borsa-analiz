# -*- coding: utf-8 -*-
"""STRES TESTİ — ani çöküş / kara kuğu: grid ve sermaye koruma davranışı.

Meta ::HATIRLAT4: trendde grid envanter biriktiriyor; çöküşte en büyük kayıp
orada olur. Stres olmadan risk tam ölçülmez.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok. Senaryo analizi.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ui import grid_attribution as ga, capital_preservation as cp


def _fin(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def crash_path(close: Any, *, crash_pct: float = -0.20,
               recovery_bars: int = 24, crash_at: float = 0.7) -> dict[str, Any]:
    """Gerçek fiyat yoluna ani düşüş + kısmi toparlanma enjekte et (sentetik)."""
    c = np.asarray([_fin(x) for x in ([] if close is None else close)], dtype=float)
    n = len(c)
    if n < 60:
        return {"ok": False, "reason": "stres:veri_yok", "live_allowed": False}
    t0 = int(n * min(0.95, max(0.2, float(crash_at))))
    shock = min(-0.01, float(crash_pct))
    path = c.copy()
    post = c[t0] * (1.0 + shock)
    rb = max(1, int(recovery_bars))
    for j in range(t0, n):
        k = j - t0
        # toparlanma: düşüşün %60'ı rb bar içinde geri gelir
        frac = min(1.0, k / rb)
        path[j] = post + (c[t0] - post) * 0.60 * frac
    return {"ok": True, "close": path.tolist(), "crash_at": t0,
            "crash_pct": shock, "recovery_bars": rb,
            "note": "sentetik kara kuğu; gerçek piyasa verisi değildir",
            "live_allowed": False}


def grid_stress(close: Any, high: Any, low: Any, regimes: Any, *,
                crash_pct: float = -0.20) -> dict[str, Any]:
    """Çöküş senaryosunda grid equity'si: max DD, en kötü bar, nihai sonuç."""
    path = crash_path(close, crash_pct=crash_pct)
    if not path["ok"]:
        return {"ok": False, "reason": "grid_stres:veri_yok", "live_allowed": False}
    c = np.asarray(path["close"], dtype=float)
    ch = np.maximum(np.asarray(high, dtype=float), c)
    cl = np.minimum(np.asarray(low, dtype=float), c)
    sim = ga.simulate_grid(c, ch, cl, regimes)
    if not sim["ok"]:
        return {"ok": False, "reason": "grid_stres:sim_yok", "live_allowed": False}
    pnl = np.asarray(sim["pnl"], dtype=float)
    equity = np.cumsum(pnl)
    peak = np.maximum.accumulate(equity)
    dd = equity - peak
    max_dd = float(np.min(dd)) if len(dd) else 0.0
    worst_bar = float(np.min(pnl)) if len(pnl) else 0.0
    return {"ok": True, "total_pnl": round(float(equity[-1]), 4),
            "max_drawdown": round(max_dd, 4),
            "worst_bar_pnl": round(worst_bar, 4),
            "crash_at": path["crash_at"], "fills": sim["fills"],
            "inventory": sim["inventory"],
            "note": "çöküşte grid envanteri mark-to-market kaybeder",
            "live_allowed": False}


def capital_stress(f: Any, win_rate: Any, payoff_ratio: Any, *,
                   streak: int = 5, n_trades: int = 100,
                   seed: int = 42) -> dict[str, Any]:
    """Kara kuğu = rastgele başlayan ARDIŞIK KAYIP SERİSİ (tek şok değil).

    Tek bir -40% fiyat şoku, f=0.16 ile portföyde sadece -6.5% eder ve normal
    kayıptan küçük kalabilir — yanıltıcıdır. Gerçek risk üst üste gelen
    kayıplardır (rejim kırılması / gap / likidite).
    """
    frac, p, b = (_fin(x) for x in (f, win_rate, payoff_ratio))
    if any(x is None for x in (frac, p, b)) or not (0 <= p <= 1) or b <= 0:
        return {"ok": False, "reason": "sermaye_stres:veri_yok", "live_allowed": False}
    base = cp.ruin_probability(frac, p, b, n_trades=n_trades, seed=seed)
    rng = np.random.default_rng(seed)
    paths = 2000
    sk = max(1, min(int(streak), int(n_trades)))
    start = rng.integers(0, max(1, n_trades - sk + 1), size=paths)
    wealth = np.ones(paths)
    fv = max(0.0, float(frac))
    for i in range(int(n_trades)):
        win = rng.random(paths) < p
        ret = np.where(win, 1.0 + fv * b, 1.0 - fv)
        in_streak = (i >= start) & (i < start + sk)
        ret = np.where(in_streak, 1.0 - fv, ret)
        wealth *= ret
    stressed = float(np.mean(wealth <= 0.5))
    return {"ok": True, "base_ruin": base.get("ruin_probability"),
            "stressed_ruin": round(stressed, 6),
            "increase": round(stressed - float(base.get("ruin_probability") or 0), 6),
            "streak": sk, "live_allowed": False}


def audit(close: Any, high: Any, low: Any, regimes: Any, *,
          f: float = 0.0, p: float = 0.45, b: float = 1.0) -> dict[str, Any]:
    """Birleşik stres denetimi."""
    g = grid_stress(close, high, low, regimes)
    c = capital_stress(f, p, b)
    if not g["ok"] or not c["ok"]:
        return {"ok": False, "reason": "stres_audit:veri_yok", "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "grid_total": g["total_pnl"], "grid_max_dd": g["max_drawdown"],
            "worst_bar": g["worst_bar_pnl"], "stock": g["inventory"],
            "base_ruin": c["base_ruin"], "stressed_ruin": c["stressed_ruin"],
            "reason": ("ani çöküşte grid envanteri ve Kelly riski artar; "
                       "stres sonucu tek başına GO değil, NO-GO korunur"),
            "live_allowed": False}
