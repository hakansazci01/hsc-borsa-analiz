# -*- coding: utf-8 -*-
"""::DEV198 — Rejim filtreli, maliyet farkındalıklı strateji adayları.

Yol haritası: yatay piyasada işlem açmamak (mean-reversion maliyeti
yiyor), trend rejiminde trend izlemek, maker maliyetiyle işlem maliyetini
düşürmek ve oynaklık çok düşükken sessiz kalmak.

Gerçek emir YOK. Sonuçlar GO vermez; yalnızca aday ölçer.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ui import cost_aware_strategy as cas, fee_model, order_gate, scientific


def regime(prices: list[float], window: int = 20) -> list[int]:
    """1 = trend yukarı, 0 = yatay/aşağı (işlem yok)."""
    s = cas.sma(prices, window)
    out: list[int] = []
    for i in range(len(prices)):
        if not np.isfinite(s[i]) or s[i] <= 0:
            out.append(0)
            continue
        slope = s[i] - (s[i - 5] if i >= 5 and np.isfinite(s[i - 5]) else s[i])
        out.append(1 if prices[i] > s[i] and slope > 0 else 0)
    return out


def volatility(prices: list[float], window: int = 20) -> list[float]:
    out: list[float] = []
    for i in range(1, len(prices)):
        chunk = prices[max(0, i - window):i]
        if len(chunk) < 3:
            out.append(0.0)
            continue
        rets = [(chunk[j] - chunk[j - 1]) / chunk[j - 1]
                for j in range(1, len(chunk))]
        out.append(float(np.std(rets)) * 100.0)
    return [0.0] + out


def backtest(prices: list[float], *, cost_pct: float, lam: float = 2.0,
             use_regime: bool = True, vol_floor: float = 0.15) -> dict[str, Any]:
    """Long-only; rejim ve oynaklık filtreli maliyet-farkındalıklı çevrim."""
    if len(prices) < 60:
        return {"ok": True, "ran": False, "reason": "yetersiz veri"}
    sig = cas.trend_signal(prices)
    reg = regime(prices)
    vol = volatility(prices)
    threshold = lam * cost_pct / 100.0
    position, trade_ret, closed = 0, 0.0, []
    for i in range(1, len(prices)):
        allow = (not use_regime or reg[i - 1] == 1) and vol[i - 1] >= vol_floor
        entry = sig[i - 1] if allow else 0.0
        if position == 0 and entry > threshold:
            # ::DEV212 — maliyet tur başına bir kez.
            position, trade_ret = 1, -cost_pct / 100.0
        elif position == 1:
            trade_ret += (prices[i] - prices[i - 1]) / prices[i - 1]
            if entry < 0:
                closed.append(trade_ret)
                position, trade_ret = 0, 0.0
    arr = np.array(closed, dtype=float)
    wins = int(np.sum(arr > 0))
    return {"ok": True, "ran": True, "returns": arr,
            "trades": len(closed), "wins": wins, "losses": len(closed) - wins,
            "net_pct": round(float(np.sum(arr)) * 100, 6)}


def evaluate(prices: list[float], *, folds: int = 8,
             use_maker: bool = False) -> dict[str, Any]:
    """Rejim filtreli adayı walk-forward ile DSR/PBO üzerinden ölçer."""
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "gerçek emir yolu açık",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    model = fee_model.from_config()
    key = "round_trip_maker_pct" if use_maker else "round_trip_taker_pct"
    cost = float(model.get(key, 0)) * 100.0
    series = [float(x) for x in prices if float(x) > 0]
    if len(series) < 60:
        return {"ok": True, "ran": False, "reason": "yetersiz veri",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    size = max(20, len(series) // max(2, folds))
    trials: list[np.ndarray] = []
    fold_net: list[float] = []
    full = backtest(series, cost_pct=cost)
    for start in range(0, len(series) - size, size):
        r = backtest(series[start:start + size + 1], cost_pct=cost)
        if r.get("ran"):
            trials.append(np.asarray(r["returns"], dtype=float))
            fold_net.append(r["net_pct"])
    dsr = scientific.deflated_sharpe(trials)
    pbo = scientific.pbo_cscv(trials)
    return {"ok": True, "ran": True, "cost_pct": round(cost, 6),
            "use_maker": bool(use_maker),
            "net_pct": full.get("net_pct"), "trades": full.get("trades"),
            "wins": full.get("wins"), "losses": full.get("losses"),
            "folds_net_pct": fold_net,
            "positive_folds": sum(1 for x in fold_net if x > 0),
            "total_folds": len(fold_net),
            "dsr": dsr, "pbo": pbo,
            "verdict": "NO-GO", "go": False, "live_allowed": False}
