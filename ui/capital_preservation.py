"""SERMAYE KORUMA — Kelly / yarım Kelly + max drawdown + iflas olasılığı.

Meta ::ARASTIR9: şu an sabit ₺506 kullanılıyor, risk bazlı büyüklük yok.
Kaynaklar: Kelly (1956), Venym Labs (2026) drawdown-constrained Kelly,
Sukhov (2026) Bayes Grossman-Zhou, Risk-Constrained Kelly (arXiv 1603.06183).

KURAL: Edge yoksa Kelly ≤ 0 → pozisyon YOK. Bu modül yalnızca risk analizi
üretir; emir göndermez, canlı modu açmaz, brüt kâr iddiası vermez.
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


def kelly_fraction(win_rate: Any, payoff_ratio: Any) -> dict[str, Any]:
    """f* = p − q/b  (p: kazanma olasılığı, b: kazanç/kayıp oranı)."""
    p, b = _fin(win_rate), _fin(payoff_ratio)
    if p is None or b is None or not (0 <= p <= 1) or b <= 0:
        return {"ok": False, "reason": "kelly:veri_yok", "live_allowed": False}
    q = 1.0 - p
    f = p - q / b
    return {"ok": True, "kelly": round(f, 6), "win_rate": p, "payoff": b,
            "edge": round(p * b - q, 6),
            "note": "f<=0 ise bahis YOK", "live_allowed": False}


def fractional_kelly(f: Any, fraction: float = 0.5) -> dict[str, Any]:
    """Tam Kelly agresiftir; yarım/çeyrek Kelly standart temkinli yaklaşımdır."""
    k = _fin(f)
    frac = _fin(fraction)
    if k is None or frac is None or frac <= 0 or frac > 1:
        return {"ok": False, "reason": "fraksiyon:veri_yok", "live_allowed": False}
    size = max(0.0, k * frac)
    return {"ok": True, "fraction": frac, "size": round(size, 6),
            "live_allowed": False}


def drawdown_cap(sigma_annual: Any, *, max_drawdown: float = 0.20,
                 horizon_days: float = 90.0, z: float = 1.645) -> dict[str, Any]:
    """f_dd = −ln(1−Dmax) / (σ·√T·z) — drawdown bütçesinden bağımsız limit."""
    sd, dd, T, zz = (_fin(x) for x in (sigma_annual, max_drawdown, horizon_days, z))
    if any(x is None for x in (sd, dd, T, zz)) or sd <= 0 or not (0 < dd < 1) or T <= 0 or zz <= 0:
        return {"ok": False, "reason": "dd_cap:veri_yok", "live_allowed": False}
    limit = -math.log(1.0 - dd) / (sd * math.sqrt(T / 365.0) * zz)
    return {"ok": True, "drawdown_cap": round(limit, 6),
            "max_drawdown": dd, "horizon_days": T, "confidence_z": zz,
            "note": "edge tahmininden bağımsız; kısıt bağlayıcı olabilir",
            "live_allowed": False}


def ruin_probability(f: Any, win_rate: Any, payoff_ratio: Any, *,
                     n_trades: int = 100, ruin_level: float = 0.5,
                     seed: int = 42, paths: int = 2000) -> dict[str, Any]:
    """Monte Carlo: sermaye ruin_level altına düşme olasılığı."""
    frac, p, b = (_fin(x) for x in (f, win_rate, payoff_ratio))
    n = int(n_trades)
    if any(x is None for x in (frac, p, b)) or n < 2 or paths < 100 or not (0 <= p <= 1) or b <= 0:
        return {"ok": False, "reason": "iflas:veri_yok", "live_allowed": False}
    rng = np.random.default_rng(seed)
    fv = max(0.0, float(frac))
    wins = rng.random((int(paths), n)) < p
    wealth = np.ones(int(paths), dtype=float)
    for i in range(n):
        wealth *= np.where(wins[:, i], 1.0 + fv * b, 1.0 - fv)
    prob = float(np.mean(wealth <= float(ruin_level)))
    return {"ok": True, "ruin_probability": round(prob, 6), "paths": int(paths),
            "n_trades": n, "ruin_level": float(ruin_level),
            "live_allowed": False}


def sizing(win_rate: Any, payoff_ratio: Any, sigma_annual: Any, capital: Any,
           *, fraction: float = 0.5, max_drawdown: float = 0.20,
           horizon_days: float = 90.0) -> dict[str, Any]:
    """Önerilen büyüklük = min(yarım Kelly, drawdown limiti, 0)."""
    k = kelly_fraction(win_rate, payoff_ratio)
    if not k["ok"]:
        return {"ok": False, "reason": "boyutlandirma:veri_yok", "live_allowed": False}
    half = fractional_kelly(k["kelly"], fraction)
    cap = drawdown_cap(sigma_annual, max_drawdown=max_drawdown, horizon_days=horizon_days)
    if not cap["ok"]:
        return {"ok": False, "reason": "boyutlandirma:dd_yok", "live_allowed": False}
    size = min(half["size"], cap["drawdown_cap"])
    size = max(0.0, size)
    c = _fin(capital)
    amount = size * c if c is not None else None
    return {"ok": True, "kelly": k["kelly"], "half_kelly": half["size"],
            "drawdown_cap": cap["drawdown_cap"], "recommended_fraction": round(size, 6),
            "capital": c, "amount": None if amount is None else round(amount, 2),
            "no_trade": size <= 0, "live_allowed": False}


def audit(win_rate: Any, payoff_ratio: Any, sigma_annual: Any, capital: Any) -> dict[str, Any]:
    """Edge yoksa Kelly ≤ 0 → NO-GO, pozisyon yok."""
    s = sizing(win_rate, payoff_ratio, sigma_annual, capital)
    if not s["ok"]:
        return {"ok": False, "reason": "sermaye_audit:veri_yok", "live_allowed": False}
    ruin = ruin_probability(max(0.0, s["kelly"]), win_rate, payoff_ratio)
    go = bool(s["recommended_fraction"] > 0 and s["kelly"] > 0)
    return {"ok": True, "go": go, "verdict": "GO-adayı" if go else "NO-GO",
            "kelly": s["kelly"], "recommended_fraction": s["recommended_fraction"],
            "amount": s["amount"], "ruin_probability": ruin.get("ruin_probability"),
            "reason": ("edge yoksa f*<=0 → bahis yok; risk bazlı büyüklük "
                       "tek başına GO değil, 4 kapı ayrıca gerekir"),
            "live_allowed": False}
