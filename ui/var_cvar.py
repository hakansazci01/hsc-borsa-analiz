# -*- coding: utf-8 -*-
"""VaR / CVaR — %95-%99 beklenen kayıp ve sermaye yeterliliği.

Meta ::HATIRLAT10: stres tek senaryo gösterdi; VaR/CVaR dağılımın tamamını ölçer.
HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok. Risk analizi.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

Z = {0.90: 1.282, 0.95: 1.645, 0.99: 2.326}


def _fin(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def _clean(returns: Any) -> np.ndarray:
    vals = [_fin(x) for x in ([] if returns is None else returns)]
    return np.asarray([v for v in vals if v is not None], dtype=float)


def historical_var(returns: Any, confidence: float = 0.95) -> dict[str, Any]:
    """Tarihsel VaR: getirilerin alt confidence-quantili (kayıp pozitif)."""
    r = _clean(returns)
    c = _fin(confidence)
    if len(r) < 60 or c is None or not (0.5 < c < 1.0):
        return {"ok": False, "reason": "var:veri_yok", "live_allowed": False}
    q = float(np.quantile(r, 1.0 - c))
    return {"ok": True, "confidence": c, "var": round(-q, 8),
            "quantile": round(q, 8), "method": "historical",
            "note": "kayıp pozitif ifade edilir", "live_allowed": False}


def historical_cvar(returns: Any, confidence: float = 0.95) -> dict[str, Any]:
    """CVaR / Expected Shortfall: VaR'ı aşan kayıpların ortalaması."""
    r = _clean(returns)
    v = historical_var(r, confidence)
    if not v["ok"]:
        return {"ok": False, "reason": "cvar:veri_yok", "live_allowed": False}
    cutoff = -float(v["var"])
    tail = r[r <= cutoff]
    if len(tail) == 0:
        return {"ok": False, "reason": "cvar:kuyruk_yok", "live_allowed": False}
    es = -float(np.mean(tail))
    return {"ok": True, "confidence": v["confidence"], "var": v["var"],
            "cvar": round(es, 8), "tail_n": int(len(tail)),
            "method": "historical", "live_allowed": False}


def parametric_var(returns: Any, confidence: float = 0.95) -> dict[str, Any]:
    """Normal dağılım varsayımıyla VaR (karşılaştırma için)."""
    r = _clean(returns)
    c = _fin(confidence)
    if len(r) < 60 or c is None or not (0.5 < c < 1.0):
        return {"ok": False, "reason": "param_var:veri_yok", "live_allowed": False}
    z = Z.get(round(c, 2), None)
    if z is None:
        return {"ok": False, "reason": "param_var:z_yok", "live_allowed": False}
    mu, sd = float(np.mean(r)), float(np.std(r))
    return {"ok": True, "confidence": c, "var": round(-(mu - z * sd), 8),
            "mean": round(mu, 8), "std": round(sd, 8),
            "method": "parametric", "live_allowed": False}


def capital_adequacy(capital: float, exposure: float, cvar: float,
                     tolerance: float = 0.25) -> dict[str, Any]:
    """CVaR'a göre gereken sermaye: exposure × cvar / tolerans."""
    cap, exp, cv, tol = (_fin(x) for x in (capital, exposure, cvar, tolerance))
    if any(x is None for x in (cap, exp, cv, tol)) or cap <= 0 or exp < 0 or cv < 0 or tol <= 0:
        return {"ok": False, "reason": "sermaye_yeterlilik:veri_yok", "live_allowed": False}
    expected_loss = exp * cv
    required = expected_loss / tol
    return {"ok": True, "capital": cap, "expected_loss": round(expected_loss, 4),
            "required_capital": round(required, 4),
            "adequate": cap >= required, "headroom": round(cap - required, 4),
            "live_allowed": False}


def audit(returns: Any, capital: float = 506.0, exposure: float = 506.0) -> dict[str, Any]:
    """95/99 VaR+CVaR ve sermaye yeterliliği — GO üretmez."""
    v95 = historical_var(returns, 0.95)
    c95 = historical_cvar(returns, 0.95)
    v99 = historical_var(returns, 0.99)
    c99 = historical_cvar(returns, 0.99)
    if not all(x["ok"] for x in (v95, c95, v99, c99)):
        return {"ok": False, "reason": "var_audit:veri_yok", "live_allowed": False}
    cap = capital_adequacy(capital, exposure, c99["cvar"])
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "var95": v95["var"], "cvar95": c95["cvar"],
            "var99": v99["var"], "cvar99": c99["cvar"],
            "capital_adequate": cap["adequate"], "required_capital": cap["required_capital"],
            "reason": ("VaR/CVaR risk ölçümüdür; yeterli sermaye bile alpha değildir, "
                       "4 kapı geçilmeden karar etkilemez"),
            "live_allowed": False}
