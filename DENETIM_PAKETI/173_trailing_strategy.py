# -*- coding: utf-8 -*-
"""::DEV206 — Trend + ATR izleyen stop, maliyet farkındalıklı.

Araştırma: trend izleme, az sayıda büyük kazanç ve çok sayıda küçük
kayıpla çalışır; sabit eşikle sık çıkış maliyeti yer. Giriş yine
sinyal > maliyet×λ, çıkış ATR tabanlı izleyen stop veya trend bozulması.

Gerçek emir YOK. GO vermez; aday ölçer.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ui import cost_aware_strategy as cas, fee_model, order_gate, scientific


def atr_pct(prices: list[float], window: int = 20) -> list[float]:
    out: list[float] = []
    for i in range(1, len(prices)):
        chunk = prices[max(1, i - window):i + 1]
        if len(chunk) < 3:
            out.append(0.0)
            continue
        moves = [abs(chunk[j] - chunk[j - 1]) / chunk[j - 1]
                 for j in range(1, len(chunk))]
        out.append(float(np.mean(moves)) * 100.0)
    return [0.0] + out


def backtest(prices: list[float], *, cost_pct: float, lam: float = 2.0,
             trail_atr: float = 2.0) -> dict[str, Any]:
    """Long-only; ATR izleyen stop'lu çevrim."""
    if len(prices) < 60:
        return {"ok": True, "ran": False, "reason": "yetersiz veri"}
    sig = cas.trend_signal(prices)
    atr = atr_pct(prices)
    threshold = lam * cost_pct / 100.0
    position, peak, entry, trade_ret, closed = 0, 0.0, 0.0, 0.0, []
    for i in range(1, len(prices)):
        price = prices[i]
        if position == 0:
            if sig[i - 1] > threshold and atr[i - 1] > 0:
                # ::DEV212 — tur başına BİR maliyet (gidiş-dönüş toplamı).
                position, entry, peak, trade_ret = 1, price, price, -cost_pct / 100.0
        else:
            trade_ret += (price - prices[i - 1]) / prices[i - 1]
            peak = max(peak, price)
            stop = trail_atr * atr[i - 1] / 100.0
            if price < peak * (1 - stop) or sig[i - 1] < 0:
                closed.append(trade_ret)
                position, trade_ret = 0, 0.0
    arr = np.array(closed, dtype=float)
    wins = int(np.sum(arr > 0))
    return {"ok": True, "ran": True, "returns": arr,
            "trades": len(closed), "wins": wins, "losses": len(closed) - wins,
            "net_pct": round(float(np.sum(arr)) * 100, 6)}


def evaluate(prices: list[float], *, folds: int = 10,
             lam: float = 2.0, trail_atr: float = 2.0) -> dict[str, Any]:
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "gerçek emir yolu açık",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    cost = float(fee_model.from_config().get("round_trip_taker_pct", 0)) * 100.0
    series = [float(x) for x in prices if float(x) > 0]
    if len(series) < 200:
        return {"ok": True, "ran": False, "reason": "yetersiz veri",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    size = max(50, len(series) // folds)
    full = backtest(series, cost_pct=cost, lam=lam, trail_atr=trail_atr)
    trials: list[np.ndarray] = []
    for start in range(0, len(series) - size, size):
        r = backtest(series[start:start + size + 1], cost_pct=cost,
                     lam=lam, trail_atr=trail_atr)
        if r.get("ran"):
            trials.append(np.asarray(r["returns"], dtype=float))
    if len(trials) < 2:
        return {"ok": True, "ran": False, "reason": "fold yetersiz",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    return {"ok": True, "ran": True, "cost_pct": round(cost, 6),
            "lambda": lam, "trail_atr": trail_atr,
            "net_pct": full.get("net_pct"), "trades": full.get("trades"),
            "wins": full.get("wins"), "losses": full.get("losses"),
            "dsr": scientific.deflated_sharpe(trials),
            "pbo": scientific.pbo_cscv(trials),
            "verdict": "NO-GO", "go": False, "live_allowed": False}
