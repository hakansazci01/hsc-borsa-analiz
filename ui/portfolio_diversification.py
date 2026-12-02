# -*- coding: utf-8 -*-
"""KORELASYON / ÇEŞİTLENDİRME — BTC+ETH portföyü riski azaltır mı, edge yaratır mı?

Meta ::HATIRLAT9: sağlamlık matrisi BTC/ETH'yi ayrı gösterdi; portföy etkisi
ölçülmedi. Çeşitlendirme riski düşürebilir ama ALPHA YARATMAZ.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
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


def log_returns(close: Any) -> list[float]:
    c = [_fin(x) for x in ([] if close is None else close)]
    c = [x for x in c if x is not None and x > 0]
    return [math.log(c[i] / c[i - 1]) for i in range(1, len(c))]


def align(a: Any, b: Any) -> tuple[np.ndarray, np.ndarray]:
    x, y = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    n = min(len(x), len(y))
    return x[:n], y[:n]


def rolling_correlation(a: Any, b: Any, window: int = 40) -> dict[str, Any]:
    """Causal rolling Pearson korelasyonu."""
    x, y = align(a, b)
    n, w = len(x), max(10, int(window))
    if n < w + 10:
        return {"ok": False, "reason": "korelasyon:veri_yok", "live_allowed": False}
    out = np.full(n, np.nan)
    for t in range(w, n):
        xs, ys = x[t - w:t], y[t - w:t]
        sx, sy = float(np.std(xs)), float(np.std(ys))
        out[t] = float(np.corrcoef(xs, ys)[0, 1]) if sx > 0 and sy > 0 else 0.0
    finite = out[np.isfinite(out)]
    return {"ok": True, "series": out.tolist(), "window": w,
            "mean": round(float(np.mean(finite)), 6) if len(finite) else None,
            "latest": round(float(finite[-1]), 6) if len(finite) else None,
            "live_allowed": False}


def portfolio_vol(sigma_a: float, sigma_b: float, rho: float,
                  weight_a: float = 0.5) -> dict[str, Any]:
    """İki varlıklı portföy volatilitesi ve çeşitlendirme oranı."""
    sa, sb, r, wa = (_fin(x) for x in (sigma_a, sigma_b, rho, weight_a))
    if any(x is None for x in (sa, sb, r, wa)) or sa <= 0 or sb <= 0 or wa < 0 or wa > 1:
        return {"ok": False, "reason": "portfoy_vol:veri_yok", "live_allowed": False}
    wb = 1.0 - float(wa)
    var = wa ** 2 * sa ** 2 + wb ** 2 * sb ** 2 + 2 * wa * wb * float(r) * sa * sb
    vol = math.sqrt(max(var, 0.0))
    weighted = float(wa) * sa + wb * sb
    ratio = weighted / vol if vol > 0 else None
    return {"ok": True, "vol": round(vol, 8), "weighted_avg_vol": round(weighted, 8),
            "diversification_ratio": None if ratio is None else round(ratio, 6),
            "benefit": bool(ratio is not None and ratio > 1.0),
            "live_allowed": False}


def correlation_break(sigma_a: float, sigma_b: float, rho_now: float,
                      weight_a: float = 0.5, rho_crisis: float = 0.95) -> dict[str, Any]:
    """Krizde korelasyon 1'e yaklaşırsa çeşitlendirme faydası kaybolur."""
    now = portfolio_vol(sigma_a, sigma_b, rho_now, weight_a)
    crisis = portfolio_vol(sigma_a, sigma_b, rho_crisis, weight_a)
    if not now["ok"] or not crisis["ok"]:
        return {"ok": False, "reason": "korelasyon_kirilma:veri_yok", "live_allowed": False}
    return {"ok": True, "normal_vol": now["vol"], "crisis_vol": crisis["vol"],
            "vol_increase_pct": round((crisis["vol"] / now["vol"] - 1.0) * 100.0, 4),
            "benefit_lost": crisis["diversification_ratio"] is not None
                            and crisis["diversification_ratio"] < 1.01,
            "live_allowed": False}


def audit(btc_close: Any, eth_close: Any) -> dict[str, Any]:
    rb, re = log_returns(btc_close), log_returns(eth_close)
    corr = rolling_correlation(rb, re, 40)
    if not corr["ok"]:
        return {"ok": False, "reason": "portfoy_audit:veri_yok", "live_allowed": False}
    sa = float(np.std(np.asarray(rb)[-200:]))
    sb = float(np.std(np.asarray(re)[-200:]))
    rho = corr["latest"] or 0.0
    pv = portfolio_vol(sa, sb, rho)
    brk = correlation_break(sa, sb, rho)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "correlation": rho, "diversification_ratio": pv["diversification_ratio"],
            "benefit": pv["benefit"], "crisis_vol_increase_pct": brk["vol_increase_pct"],
            "reason": ("çeşitlendirme riski azaltabilir ama alpha yaratmaz; "
                       "korelasyon kırılırsa fayda kaybolur, NO-GO korunur"),
            "live_allowed": False}
