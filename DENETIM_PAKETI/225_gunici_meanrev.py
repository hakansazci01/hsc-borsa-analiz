# -*- coding: utf-8 -*-
"""::DEV227 — BIST/dünya hisseleri için gün içi ortalama-geri dönüş (kağıt).

Mevcut yapıyı birleştirir:
- 1dk/5dk mum kaynağı: `ui/intraday.py` (TradingView stream buffer)
- Sinyal: `cost_aware_strategy.meanrev_signal`
- Maliyet: `bist_maliyet.gidis_donus_maliyeti` (BIST tarifesi, %0,2108)
- Doğrulama: walk-forward + DSR/PBO, her zaman NO-GO

Karar motoruna (`trade_engine`, `intraday_signal`) ve emir kapısına
dokunulmaz. Yalnızca kağıt sinyal/analiz üretir; GERÇEK EMİR YOK.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ui import bist_maliyet, cost_aware_strategy as cas, order_gate, scientific


def maliyet() -> float:
    """BIST gidiş-dönüş maliyeti (yüzde)."""
    return float(bist_maliyet.gidis_donus_maliyeti())


def karar(prices: list[float], *, cost_pct: float | None = None,
          window: int = 20, lam: float = 2.0) -> dict[str, Any]:
    """Son barda AL / BEKLE / SAT sinyali (kâr iddiası değil)."""
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "decision": "BEKLE",
                "verdict": "NO-GO", "live_allowed": False}
    if len(prices) < window + 5:
        return {"ok": True, "ran": False, "reason": "yetersiz veri",
                "decision": "BEKLE", "verdict": "NO-GO", "live_allowed": False}
    c = float(cost_pct) if cost_pct is not None else maliyet()
    sig = cas.meanrev_signal(prices, window)
    esik = lam * c / 100.0
    son = float(sig[-1])
    karar_metni = "AL" if son > esik else ("SAT" if son < -esik else "BEKLE")
    return {"ok": True, "ran": True, "decision": karar_metni,
            "score": round(son, 6), "threshold": round(esik, 6),
            "cost_pct": round(c, 4), "verdict": "NO-GO",
            "go": False, "live_allowed": False}


def evaluate(prices: list[float], *, cost_pct: float | None = None,
             window: int = 20, lam: float = 2.0,
             folds: int = 8) -> dict[str, Any]:
    """Walk-forward doğrulama + deflate edilmiş Sharpe / PBO."""
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "emir kapısı açık",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    c = float(cost_pct) if cost_pct is not None else maliyet()
    n = len(prices)
    if n < 300:
        return {"ok": True, "ran": False, "reason": "yetersiz veri",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    sig = cas.meanrev_signal(prices, window)
    full = cas.backtest(prices, sig, cost_pct=c, lam=lam)
    if not full.get("ran"):
        return {**full, "verdict": "NO-GO", "go": False, "live_allowed": False}
    trials: list[np.ndarray] = []
    for k in range(2, folds + 1):
        alt = prices[:int(n * k / folds)]
        if len(alt) < window + 30:
            continue
        s2 = cas.meanrev_signal(alt, window)
        r = cas.backtest(alt, s2, cost_pct=c, lam=lam)
        if r.get("ran") and len(r["returns"]) >= 2:
            trials.append(np.asarray(r["returns"], dtype=float))
    dsr = scientific.deflated_sharpe(trials) if len(trials) >= 2 else {
        "available": False, "reason": "fold yetersiz"}
    pbo = scientific.pbo_cscv(trials) if len(trials) >= 2 else {
        "available": False, "reason": "fold yetersiz"}
    return {"ok": True, "ran": True, "cost_pct": round(c, 4),
            "net_pct": full["net_pct"], "trades": full["trades"],
            "wins": full["wins"], "dsr": dsr, "pbo": pbo,
            "verdict": "NO-GO", "go": False, "live_allowed": False}
