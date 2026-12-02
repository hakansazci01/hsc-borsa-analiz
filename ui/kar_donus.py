# -*- coding: utf-8 -*-
"""::DEV215 — 'Al, kâr gelince sat, başka fırsata geç' simülasyonu.

Gerçek fiyat serileri, maliyet tur başına bir kez. Kural:
- Her barda sembolleri trend gücüne göre sırala.
- Eşiği aşan en iyisi varsa gir.
- Kâr hedefi veya ATR izleyen stop veya trend bozulması → çık, tekrar tara.

Gerçek emir YOK, GO vermez.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ui import cost_aware_strategy as cas, fee_model, order_gate, scientific
from ui import trailing_strategy as ts


def simulate(series: dict[str, list[float]], *, cost_pct: float,
             target_pct: float = 1.8, trail_atr: float = 2.0,
             lam: float = 3.0, exit_mode: str = "target") -> dict[str, Any]:
    if not series:
        return {"ok": True, "ran": False, "reason": "sembol yok"}
    names = list(series)
    lengths = [len(v) for v in series.values()]
    n = min(lengths)
    if n < 300:
        return {"ok": True, "ran": False, "reason": "yetersiz veri"}
    sigs = {k: cas.trend_signal(v[:n]) for k, v in series.items()}
    atrs = {k: ts.atr_pct(v[:n]) for k, v in series.items()}
    threshold = lam * cost_pct / 100.0
    held: str | None = None
    entry = peak = 0.0
    trade_ret, closed = 0.0, []
    for i in range(20, n - 1):
        if held is None:
            best = max(names, key=lambda s: sigs[s][i])
            if sigs[best][i] > threshold and atrs[best][i] > 0:
                held, entry, peak = best, series[best][i], series[best][i]
                trade_ret = -cost_pct / 100.0
        else:
            price = series[held][i]
            peak = max(peak, price)
            gain = (price - entry) / entry * 100.0
            stop = trail_atr * atrs[held][i] / 100.0
            down_tick = price < series[held][i - 1]
            # ::DEV216 — kullanıcı önerisi: kâra geçtikten sonra ilk düşüşte sat.
            first_down_after_profit = (exit_mode == "first_down"
                                       and gain > 0 and down_tick)
            if (first_down_after_profit or gain >= target_pct
                    or price < peak * (1 - stop) or sigs[held][i] < 0):
                trade_ret += (price - entry) / entry
                closed.append({"symbol": held, "ret": trade_ret,
                               "gain_pct": round(gain, 4)})
                held, trade_ret = None, 0.0
    arr = np.array([t["ret"] for t in closed], dtype=float)
    return {"ok": True, "ran": True, "trades": closed,
            "count": len(closed), "net_pct": round(float(np.sum(arr)) * 100, 6),
            "wins": int(np.sum(arr > 0)),
            "returns": arr.tolist()}


def evaluate(series: dict[str, list[float]], *, cost_pct: float | None = None,
             folds: int = 6) -> dict[str, Any]:
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "gerçek emir yolu açık",
                "verdict": "NO-GO", "live_allowed": False, "go": False}
    if cost_pct is None:
        cost_pct = float(fee_model.from_config().get(
            "round_trip_taker_pct", 0)) * 100.0
    n = min(len(v) for v in series.values()) if series else 0
    if n < 600:
        return {"ok": True, "ran": False, "reason": "yetersiz veri",
                "verdict": "NO-GO", "live_allowed": False, "go": False}
    return {"ok": True, "ran": True, "cost_pct": cost_pct,
            "full": {k: v for k, v in simulate(series, cost_pct=cost_pct).items()
                     if k != "trades"},
            "trades": simulate(series, cost_pct=cost_pct).get("trades", []),
            "verdict": "NO-GO", "go": False, "live_allowed": False}
