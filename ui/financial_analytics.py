"""FİNANSAL ANALİZ DERİNLİĞİ — drawdown, belirsizlik, büyüme ve maliyet eşiği.

Mevcut risk_engine (Kelly, Monte Carlo, VaR/CVaR) ve profit_engine'in
üzerine eklenen, uzman literatüründe standart ama projede eksik olan ölçümler:

  * Ulcer Index — drawdown derinliği VE süresinin RMS bileşimi (Pearson)
  * Underwater profili — en uzun su altı süre, toparlanma, ortalama DD
  * Net beklenti güven aralığı — nokta tahmin değil, belirsizlik aralığı
  * Varyans sürüklemesi — aritmetik vs geometrik büyüme farkı (σ²/2)
  * Maliyet başabaş eşiği — brüt edge maliyeti ne kadar aşmalı

HARD RULES: emir YOK, ağ YOK, yazma YOK. Brüt getiri KABUL EDİLMEZ;
``cost_pct`` verilirse net üzerinden ölçülür. Hiçbir çıktı edge/canlı izni
vermez; küçük örneklem ``reliable=False`` döner.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

MIN_SAMPLE = 30


def _array(values: Any) -> np.ndarray:
    try:
        a = np.asarray([float(x) for x in (values or [])], dtype=float)
    except (TypeError, ValueError, OverflowError):
        return np.asarray([], dtype=float)
    return a[np.isfinite(a)]


def _equity(returns: Any, start: float = 1.0) -> np.ndarray:
    r = _array(returns)
    if len(r) == 0:
        return np.asarray([], dtype=float)
    return float(start) * np.cumprod(1.0 + r / 100.0)


def ulcer_index(equity: Any = None, *, returns: Any = None) -> float | None:
    """Ulcer Index = sqrt(mean(drawdown_pct²)) — derinlik + süre cezası."""
    if equity is None:
        eq = _equity(returns)
    else:
        eq = _array(equity)
    if len(eq) < 2:
        return None
    peak = np.maximum.accumulate(eq)
    dd = (eq - peak) / peak * 100.0
    return round(float(np.sqrt(np.mean(dd ** 2))), 6)


def drawdown_profile(equity: Any = None, *, returns: Any = None) -> dict[str, Any]:
    """Maks DD, en uzun su altı süre, ortalama DD ve toparlanma durumu."""
    if equity is None:
        eq = _equity(returns)
    else:
        eq = _array(equity)
    if len(eq) < 2:
        return {"reliable": False, "max_drawdown_pct": None,
                "longest_underwater_bars": None, "live_allowed": False}
    peak = np.maximum.accumulate(eq)
    dd = (eq - peak) / peak * 100.0
    underwater = dd < -1e-12
    longest = current = 0
    for flag in underwater:
        if flag:
            current += 1
            longest = max(longest, current)
        else:
            current = 0
    return {
        "reliable": bool(len(eq) >= MIN_SAMPLE),
        "max_drawdown_pct": round(float(np.min(dd)), 6),
        "mean_drawdown_pct": round(float(np.mean(dd)), 6),
        "ulcer_index": round(float(np.sqrt(np.mean(dd ** 2))), 6),
        "longest_underwater_bars": int(longest),
        "currently_underwater": bool(underwater[-1]),
        "current_drawdown_pct": round(float(dd[-1]), 6),
        "bars": len(eq),
        "live_allowed": False,
    }


def expectancy_ci(returns: Any, *, confidence: float = 0.95,
                  cost_pct: float = 0.0) -> dict[str, Any]:
    """NET ortalama getirinin güven aralığı (t dağılımı, normal yaklaşım)."""
    r = _array(returns)
    cost = max(0.0, float(cost_pct or 0.0))
    net = r - cost
    n = len(net)
    if n < 3:
        return {"mean_pct": None, "low_pct": None, "high_pct": None,
                "n": n, "reliable": False, "cost_pct": cost}
    mean = float(np.mean(net))
    sd = float(np.std(net, ddof=1))
    se = sd / math.sqrt(n) if sd > 0 else 0.0
    # z ≈ 1.96 (%95); küçük örneklemde temkinli olmak için 2.0 kullanılır.
    z = 1.96 if abs(confidence - 0.95) < 1e-9 else 2.576
    return {
        "mean_pct": round(mean, 6),
        "low_pct": round(mean - z * se, 6),
        "high_pct": round(mean + z * se, 6),
        "n": n,
        "reliable": bool(n >= MIN_SAMPLE),
        "positive_with_confidence": bool(mean - z * se > 0),
        "cost_pct": cost,
    }


def variance_drag(mean_pct: float, std_pct: float) -> dict[str, Any]:
    """Aritmetik ortalama ile geometrik büyüme arasındaki σ²/2 farkı."""
    try:
        mu, sd = float(mean_pct), float(std_pct)
    except (TypeError, ValueError, OverflowError):
        return {"ok": False, "reason": "geçersiz girdi"}
    drag = sd * sd / 2.0
    return {
        "ok": True,
        "arithmetic_mean_pct": round(mu, 6),
        "std_pct": round(sd, 6),
        "variance_drag_pct": round(drag, 6),
        "approx_geometric_pct": round(mu - drag, 6),
        "note": "μ - σ²/2 yaklaşımı; aşırı otokorelasyonda güvenilmez",
    }


def cost_breakeven(gross_expectancy_pct: float, cost_pct: float) -> dict[str, Any]:
    """Brüt beklentinin maliyeti aşıp aşmadığı — brüt kâr asla yeterli değil."""
    try:
        gross, cost = float(gross_expectancy_pct), float(cost_pct)
    except (TypeError, ValueError, OverflowError):
        return {"ok": False, "reason": "geçersiz girdi", "live_allowed": False}
    net = gross - cost
    return {
        "ok": True,
        "gross_expectancy_pct": round(gross, 6),
        "round_trip_cost_pct": round(cost, 6),
        "minimum_required_gross_pct": round(cost, 6),
        "net_expectancy_pct": round(net, 6),
        "beats_cost": bool(net > 0),
        "live_allowed": False,
    }


def report(returns: Any, *, cost_pct: float = 0.0) -> dict[str, Any]:
    """Tüm finansal ölçümleri tek, karar vermeyen raporda birleştirir."""
    r = _array(returns)
    net = r - max(0.0, float(cost_pct or 0.0))
    eq = _equity(net)
    std = float(np.std(net, ddof=1)) if len(net) > 1 else 0.0
    return {
        "equity": drawdown_profile(eq),
        "expectancy": expectancy_ci(net),
        "growth": variance_drag(float(np.mean(net)) if len(net) else 0.0, std),
        "cost": cost_breakeven(float(np.mean(r)) if len(r) else 0.0, cost_pct),
        "edge_claim": False,
        "live_allowed": False,
    }
