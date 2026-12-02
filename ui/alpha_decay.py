"""ALPHA BOZUNUMU + CAUSAL EWMA VOL HEDEFLEME — Meta ::ARASTIR3 madde 2.

Kaynaklar: Concretum "Fast Alphas" (half-life tanımı), Northstar Capital
(volatility targeting: w = min(L, sigma_target/sigma_t)), Lopez de Prado
(sinyal bozunumu + kapasite), McLean-Pontiff (yayın sonrası erozyon).

KURAL: Yarım ömür ve vol hedefleme RISK YÖNETİMİ aracıdır, alpha kaynağı
DEĞİLDİR. Mevcut NO-GO'yu değiştirmez. Canlı emir YOK, look-ahead YOK.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np


def _fin(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def ic_by_horizon(signal: Any, log_returns: Any, max_h: int = 12) -> dict[str, Any]:
    """Sinyal ile ileri getiriler arasında ufuk bazlı korelasyon (IC).

    forward return(t,h) = r[t+1] + ... + r[t+h] — yalnızca t'den sonraki
    barlar kullanılır, look-ahead YOK. IC tahmini betimsel/tam örneklem.
    """
    s = np.asarray([_fin(x) for x in ([] if signal is None else signal)], dtype=float)
    r = np.asarray([_fin(x) for x in ([] if log_returns is None else log_returns)], dtype=float)
    n = min(len(s), len(r))
    if n < 40 or max_h < 1:
        return {"ok": False, "reason": "ic:veri_yok", "live_allowed": False}
    out: list[dict[str, Any]] = []
    for h in range(1, int(max_h) + 1):
        if n - h < 30:
            break
        x = s[:n - h]
        y = np.array([float(np.sum(r[t + 1:t + h + 1])) for t in range(n - h)])
        if np.std(x) == 0 or np.std(y) == 0:
            ic = 0.0
        else:
            ic = float(np.corrcoef(x, y)[0, 1])
        out.append({"h": h, "ic": round(ic, 6) if math.isfinite(ic) else 0.0})
    return {"ok": True, "points": out, "n": n,
            "note": "tam örneklem IC tahmini (betimsel); ileri getiri t+1..t+h",
            "live_allowed": False}


def signal_half_life(ic_points: Any) -> dict[str, Any]:
    """Pozitif IC'lerin üstel bozunumuna log-lineer fit → yarı ömür (bar)."""
    pts = [p for p in (ic_points or []) if isinstance(p, dict)]
    good = [(float(p.get("h", 0)), float(p.get("ic", 0)))
            for p in pts if float(p.get("ic", 0) or 0) > 0 and float(p.get("h", 0) or 0) > 0]
    if len(good) < 3:
        return {"ok": False, "reason": "half_life:pozitif_ic_yok",
                "note": "edge yoksa bozunum ölçülemez", "live_allowed": False}
    hs = np.array([g[0] for g in good])
    ys = np.log(np.array([g[1] for g in good]))
    slope, intercept = np.polyfit(hs, ys, 1)
    decay = -float(slope)
    if decay <= 0 or not math.isfinite(decay):
        return {"ok": False, "reason": "half_life:bozunum_yok", "live_allowed": False}
    half = math.log(2.0) / decay
    return {"ok": True, "half_life_bars": round(half, 3), "decay": round(decay, 6),
            "ic_at_h1": round(float(np.exp(intercept)), 6),
            "n_points": len(good), "live_allowed": False}


def ewma_vol_target(log_returns: Any, *, target_vol: float = 0.01,
                    span: int = 60, cap: float = 1.0, floor: float = 0.1) -> dict[str, Any]:
    """Causal EWMA volatilite hedefleme: w[t] = min(L, sigma_target/sigma[t-1]).

    sigma[t-1] yalnızca t'den önceki getirilerle hesaplanır. İlk `span` bar
    ısınma (warm-up) olarak 1.0 ağırlık alır. `cap` kaldıraç sınırıdır.
    """
    r = np.asarray([_fin(x) for x in ([] if log_returns is None else log_returns)], dtype=float)
    if len(r) < max(30, int(span) + 2):
        return {"ok": False, "reason": "vol_target:veri_yok", "live_allowed": False}
    sp = max(2, int(span))
    lam = 1.0 - 2.0 / (sp + 1.0)
    tv = abs(_fin(target_vol) or 0.0)
    if tv <= 0:
        return {"ok": False, "reason": "vol_target:hedef_yok", "live_allowed": False}
    cap_v = max(0.0, min(float(cap), 3.0))  # en fazla 3x kaldıraç
    floor_v = max(0.0, min(float(floor), 1.0))
    v = float(np.var(r[:sp]))
    weights = np.ones(len(r), dtype=float)
    sigmas = np.zeros(len(r), dtype=float)
    for t in range(sp, len(r)):
        v = lam * v + (1.0 - lam) * float(r[t - 1] ** 2)
        sigma = math.sqrt(max(v, 1e-14))
        sigmas[t] = sigma
        raw = tv / sigma
        weights[t] = min(cap_v, max(floor_v, raw))
    return {"ok": True, "weights": weights.tolist(), "n": len(r),
            "span": sp, "lambda": round(lam, 6),
            "target_vol": tv, "cap": cap_v, "floor": floor_v,
            "mean_weight": round(float(np.mean(weights[sp:])), 6),
            "min_weight": round(float(np.min(weights[sp:])), 6),
            "max_weight": round(float(np.max(weights[sp:])), 6),
            "note": "w[t] sigma[t-1] kullanir — look-ahead yok",
            "live_allowed": False}


def audit(signal: Any, log_returns: Any, *, target_vol: float = 0.01,
          span: int = 60, max_h: int = 12) -> dict[str, Any]:
    """Birleşik denetim: bozunum + risk stabilizasyonu; NO-GO korunur."""
    ic = ic_by_horizon(signal, log_returns, max_h=max_h)
    hl = signal_half_life(ic.get("points", [])) if ic["ok"] else {"ok": False}
    vt = ewma_vol_target(log_returns, target_vol=target_vol, span=span)
    return {
        "ok": True, "go": False, "verdict": "NO-GO",
        "half_life_bars": hl.get("half_life_bars") if hl["ok"] else None,
        "mean_weight": vt.get("mean_weight") if vt["ok"] else None,
        "max_weight": vt.get("max_weight") if vt["ok"] else None,
        "reason": ("yarım ömür ve vol hedefleme risk aracıdır; "
                   "alpha kaynağı değildir, 4 kapı geçilmeden karar etkilemez"),
        "live_allowed": False,
    }
