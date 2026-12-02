# -*- coding: utf-8 -*-
"""::DEV196 — Maliyet-farkındalıklı strateji karşılaştırma (kağıt üstü).

2026 literatürü: kısa vadeli kripto sinyallerinin brüt kârı komisyon,
spread ve kaymada erir. Yürütme filtresi: sinyal büyüklüğü maliyetin
`lambda` katını aşmadan pozisyon değiştirilmez. Trend izleme ve
mean-reversion aynı veri üzerinde walk-forward ile karşılaştırılır.

Gerçek emir YOK. Sonuçlar GO vermez; kanıt üretir.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ui import fee_model, order_gate, scientific


def sma(values: list[float], window: int) -> list[float]:
    out: list[float] = []
    for i in range(len(values)):
        if i + 1 < window:
            out.append(float("nan"))
        else:
            out.append(float(np.mean(values[i + 1 - window:i + 1])))
    return out


def trend_signal(prices: list[float], fast: int = 5, slow: int = 20) -> list[float]:
    """Hızlı/slow ortalama farkı = trend yönü ve gücü."""
    f, s = sma(prices, fast), sma(prices, slow)
    return [(f[i] - s[i]) / s[i] if np.isfinite(f[i]) and np.isfinite(s[i]) and s[i] > 0
            else 0.0 for i in range(len(prices))]


def meanrev_signal(prices: list[float], window: int = 20) -> list[float]:
    """Fiyatın ortalamaya göre sapması = geri dönüş sinyali."""
    s = sma(prices, window)
    return [-(prices[i] - s[i]) / s[i] if np.isfinite(s[i]) and s[i] > 0
            else 0.0 for i in range(len(prices))]


def backtest(prices: list[float], signal: list[float], *, cost_pct: float,
             lam: float = 2.0) -> dict[str, Any]:
    """Long-only + maliyet-farkındalıklı yürütme; bar başına net getiri."""
    if len(prices) < 30:
        return {"ok": True, "ran": False, "reason": "yetersiz veri"}
    threshold = lam * cost_pct / 100.0
    position = 0
    trade_ret = 0.0
    trades_closed: list[float] = []
    for i in range(1, len(prices)):
        ret = (prices[i] - prices[i - 1]) / prices[i - 1]
        sig = signal[i - 1]
        if position == 0 and sig > threshold:
            # ::DEV212 — cost_pct GİDİŞ-DÖNÜŞ'tur; tur başına BİR kez düşülür.
            position, trade_ret = 1, -cost_pct / 100.0
        elif position == 1:
            trade_ret += ret
            if sig < 0:
                trades_closed.append(trade_ret)
                position, trade_ret = 0, 0.0
    wins = sum(1 for r in trades_closed if r > 0)
    return {"ok": True, "ran": True, "returns": trades_closed,
            "trades": len(trades_closed), "wins": wins,
            "losses": len(trades_closed) - wins,
            "net_pct": round(float(np.sum(trades_closed)) * 100, 6)}


def evaluate(prices: list[float], *, cost_pct: float | None = None,
             lam: float = 2.0, folds: int = 8) -> dict[str, Any]:
    """Trend ve mean-reversion'ı walk-forward karşılaştır, DSR/PBO üret."""
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "gerçek emir yolu açık",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    if cost_pct is None:
        cost_pct = float(fee_model.from_config().get(
            "round_trip_taker_pct", 0)) * 100.0
    series = [float(x) for x in prices if float(x) > 0]
    if len(series) < 60:
        return {"ok": True, "ran": False, "reason": "yetersiz fiyat geçmişi",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    size = max(20, len(series) // max(2, int(folds)))
    candidates = {
        "trend": trend_signal(series),
        "meanrev": meanrev_signal(series),
    }
    results: dict[str, Any] = {}
    trial_returns: list[np.ndarray] = []
    for name, signal in candidates.items():
        fold_returns: list[float] = []
        for start in range(0, len(series) - size, size):
            chunk = series[start:start + size + 1]
            sig = signal[start:start + size + 1]
            r = backtest(chunk, sig, cost_pct=cost_pct, lam=lam)
            if r.get("ran"):
                fold_returns.extend(r["returns"])
        arr = np.array(fold_returns, dtype=float)
        trial_returns.append(arr)
        results[name] = {
            "bars": len(arr),
            "net_pct": round(float(np.sum(arr)) * 100, 6),
            "expectancy_pct": round(float(np.mean(arr)) * 100, 6)
            if len(arr) else None,
            "trades": backtest(series, signal, cost_pct=cost_pct,
                               lam=lam).get("trades", 0),
        }
    dsr = scientific.deflated_sharpe(trial_returns)
    pbo = scientific.pbo_cscv(trial_returns)
    return {"ok": True, "ran": True, "cost_pct": round(cost_pct, 6),
            "lambda": lam, "candidates": results,
            "dsr": dsr, "pbo": pbo,
            "verdict": "NO-GO", "go": False, "live_allowed": False}
