"""::DEV211 — "İşlem açılsaydı başarılı olur muyduk?" analizi.

Gerçek fiyatlar, eğitimde seçilen parametreler, dokunulmamış holdout.
Kazanma oranı, kâr faktörü, maksimum düşüş ve bootstrap ile tekrarlanma
olasılığı hesaplanır. Tahmin değildir; gözlenen işlemlerin yeniden
örneklenmesidir. Gerçek emir YOK, GO vermez.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ui import cost_aware_strategy as cas
from ui import order_gate
from ui import trailing_strategy as ts


def _trade_returns(hold: list[float], lam: float, trail: float) -> list[float]:
    """Her pozisyon değişiminde oluşan net getiriyi (maliyet dahil) çıkarır."""
    sig = cas.trend_signal(hold)
    atr = ts.atr_pct(hold)
    cost = 0.006
    threshold = lam * cost
    position, peak, entry, trades = 0, 0.0, 0.0, []
    for i in range(1, len(hold)):
        price = hold[i]
        if position == 0:
            if sig[i - 1] > threshold and atr[i - 1] > 0:
                position, entry, peak = 1, price, price  # giriş işlem sayılmaz
        else:
            peak = max(peak, price)
            stop = trail * atr[i - 1] / 100.0
            if price < peak * (1 - stop) or sig[i - 1] < 0:
                trades.append((price - entry) / entry - cost)
                position = 0
    return trades


def analyze(prices: list[float], *, lam: float = 3.0, trail: float = 2.0,
            bootstrap: int = 2000) -> dict[str, Any]:
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "gerçek emir yolu açık",
                "verdict": "NO-GO", "live_allowed": False}
    series = [float(x) for x in prices if float(x) > 0]
    if len(series) < 600:
        return {"ok": True, "ran": False, "reason": "yetersiz veri",
                "verdict": "NO-GO", "live_allowed": False}
    cut = int(len(series) * 0.8)
    hold = series[cut:]
    trades = _trade_returns(hold, lam, trail)
    if len(trades) < 5:
        return {"ok": True, "ran": False, "reason": "holdout işlemi az",
                "verdict": "NO-GO", "live_allowed": False}
    arr = np.array(trades, dtype=float)
    wins = arr[arr > 0]
    losses = arr[arr <= 0]
    gross_win = float(np.sum(wins))
    gross_loss = abs(float(np.sum(losses)))
    equity = np.cumprod(1 + arr)
    drawdown = float(np.max(1 - equity / np.maximum.accumulate(equity))) * 100
    rng = np.random.default_rng(42)
    samples = np.array([float(np.sum(rng.choice(arr, size=len(arr),
                                               replace=True)))
                        for _ in range(max(100, int(bootstrap)))])
    return {
        "ok": True, "ran": True,
        "holdout_trades": len(arr),
        "win_rate": round(float(len(wins) / len(arr)), 4),
        "avg_win_pct": round(float(np.mean(wins)) * 100, 4) if len(wins) else 0.0,
        "avg_loss_pct": round(float(np.mean(losses)) * 100, 4) if len(losses) else 0.0,
        "profit_factor": round(gross_win / gross_loss, 4) if gross_loss else None,
        "total_net_pct": round(float(np.sum(arr)) * 100, 4),
        "max_drawdown_pct": round(drawdown, 4),
        "bootstrap_positive_prob": round(float(np.mean(samples > 0)), 4),
        "bootstrap_p05_pct": round(float(np.percentile(samples, 5)) * 100, 4),
        "bootstrap_p95_pct": round(float(np.percentile(samples, 95)) * 100, 4),
        "verdict": "NO-GO", "go": False, "live_allowed": False,
        "not": "Bootstrap, gözlenen işlemlerin yeniden örneklenmesidir; gelecek garantisi değildir.",
    }
