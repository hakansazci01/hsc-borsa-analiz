"""PORTFÖY RİSK MOTORU — VaR, Greeks, stress test (P1).

Pozisyonlar arası korelasyon, VaR/CVaR, beta hedge, stress senaryoları.
Emir göndermez, kapıyı açmaz.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, go=False sabit.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np


def var_cvar(returns: list[float], *, confidence: float = 0.95) -> dict[str, Any]:
    r = [float(x) for x in (returns or []) if _finite(x)]
    if len(r) < 10:
        return {"ok": False, "reason": "yetersiz_veri", "live_allowed": False}
    arr = np.asarray(r, dtype=float)
    alpha = 1.0 - float(confidence)
    q = float(np.quantile(arr, alpha))
    tail = arr[arr <= q]
    cvar = float(tail.mean()) if len(tail) else q
    return {"ok": True, "var": round(q, 6), "cvar": round(cvar, 6),
            "confidence": confidence, "n": len(r), "live_allowed": False, "go": False}


def _finite(x: Any) -> bool:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return False
    import math as _m
    return _m.isfinite(v)


def beta_hedge(portfolio_returns: list[float], hedge_returns: list[float]) -> dict[str, Any]:
    a = np.asarray([float(x) for x in portfolio_returns if _finite(x)], dtype=float)
    b = np.asarray([float(x) for x in hedge_returns if _finite(x)], dtype=float)
    n = min(len(a), len(b))
    if n < 10:
        return {"ok": False, "reason": "yetersiz_veri", "live_allowed": False}
    a, b = a[-n:], b[-n:]
    var_b = float(np.var(b))
    if var_b <= 0:
        return {"ok": False, "reason": "hedge_varyans_sifir", "live_allowed": False}
    beta = float(np.cov(a, b)[0, 1] / var_b)
    hedge_ratio = -beta
    residual = a + hedge_ratio * b
    return {"ok": True, "beta": round(beta, 6), "hedge_ratio": round(hedge_ratio, 6),
            "residual_var": round(float(np.var(residual)), 6),
            "live_allowed": False, "go": False}


def stress_test(positions: list[dict[str, Any]], scenarios: list[dict[str, Any]]) -> dict[str, Any]:
    """Pozisyon listesi + senaryo listesi → PnL etkisi."""
    if not positions:
        return {"ok": False, "reason": "pozisyon_yok", "live_allowed": False}
    results = []
    for sc in (scenarios or []):
        shock = float(sc.get("shock_pct", 0.0)) / 100.0
        pnl = 0.0
        for pos in positions:
            try:
                qty = float(pos.get("qty", 0)); price = float(pos.get("price", 0))
            except (TypeError, ValueError):
                continue
            pnl += qty * price * shock * float(pos.get("beta", 1.0))
        results.append({"name": str(sc.get("name", "scenario")), "shock_pct": sc.get("shock_pct"),
                        "pnl": round(pnl, 6)})
    return {"ok": True, "scenarios": results, "live_allowed": False, "go": False}


def correlation_matrix(returns_by_asset: dict[str, list[float]]) -> dict[str, Any]:
    keys = list(returns_by_asset.keys())
    if len(keys) < 2:
        return {"ok": False, "reason": "yetersiz_varlik", "live_allowed": False}
    series = {}
    for k in keys:
        series[k] = [float(x) for x in returns_by_asset[k] if _finite(x)]
    n = min(len(v) for v in series.values())
    if n < 5:
        return {"ok": False, "reason": "yetersiz_veri", "live_allowed": False}
    mat = np.corrcoef(np.array([series[k][-n:] for k in keys]))
    if mat.ndim == 0:
        mat = np.array([[1.0]])
    out = {keys[i]: {keys[j]: round(float(mat[i, j]), 4) for j in range(len(keys))}
            for i in range(len(keys))}
    return {"ok": True, "assets": keys, "matrix": out, "live_allowed": False, "go": False}


__all__ = ["var_cvar", "beta_hedge", "stress_test", "correlation_matrix"]
