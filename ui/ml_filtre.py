# -*- coding: utf-8 -*-
"""::DEV214 — Maliyet farkındalıklı tahmin filtresi (numpy, temiz walk-forward).

2026 literatüründeki fikir: zayıf sinyali işleme çevirme; tahmin büyüklüğü
işlem maliyetini aşmadan pozisyon açma. Basit doğrusal model (ridge) ile
uygulanır; sklearn/xgboost gerekmez, veri sızıntısı yoktur.

Gerçek emir YOK, GO vermez.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ui import fee_model, order_gate, scientific

LAGS = (1, 2, 3, 6, 12)


def features(prices: list[float]) -> np.ndarray:
    p = np.asarray(prices, dtype=float)
    rets = np.zeros_like(p)
    rets[1:] = p[1:] / p[:-1] - 1.0
    rows = []
    for i in range(len(p)):
        row = []
        for lag in LAGS:
            row.append(rets[i - lag] if i >= lag else 0.0)
        row.append(float(np.mean(rets[max(0, i - 20):i])) if i >= 20 else 0.0)
        row.append(float(np.std(rets[max(0, i - 20):i])) if i >= 20 else 0.0)
        rows.append(row)
    return np.asarray(rows, dtype=float)


def _ridge(x: np.ndarray, y: np.ndarray, alpha: float = 1.0) -> np.ndarray:
    xtx = x.T @ x + alpha * np.eye(x.shape[1])
    return np.linalg.solve(xtx, x.T @ y)


def backtest(prices: list[float], *, cost_pct: float, lam: float = 2.0,
             train_frac: float = 0.5) -> dict[str, Any]:
    if len(prices) < 300:
        return {"ok": True, "ran": False, "reason": "yetersiz veri"}
    x = features(prices)
    p = np.asarray(prices, dtype=float)
    y = np.zeros(len(p))
    y[:-1] = p[1:] / p[:-1] - 1.0  # gelecek bar getirisi (hedef)
    cut = int(len(p) * train_frac)
    threshold = lam * cost_pct / 100.0
    beta = _ridge(x[:cut], y[:cut])
    pred = x @ beta
    position, trade_ret, closed = 0, 0.0, []
    for i in range(cut, len(p) - 1):
        ret = p[i + 1] / p[i] - 1.0
        if position == 0 and pred[i] > threshold:
            position, trade_ret = 1, -cost_pct / 100.0
        elif position == 1 and pred[i] < 0:
            trade_ret += ret
            closed.append(trade_ret)
            position, trade_ret = 0, 0.0
    arr = np.asarray(closed, dtype=float)
    return {"ok": True, "ran": True, "returns": arr,
            "trades": len(arr), "wins": int(np.sum(arr > 0)),
            "losses": int(np.sum(arr <= 0)),
            "net_pct": round(float(np.sum(arr)) * 100, 6)}


def evaluate(prices: list[float], *, folds: int = 6,
             lam: float = 2.0) -> dict[str, Any]:
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "gerçek emir yolu açık",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    cost = float(fee_model.from_config().get("round_trip_taker_pct", 0)) * 100.0
    series = [float(x) for x in prices if float(x) > 0]
    if len(series) < 600:
        return {"ok": True, "ran": False, "reason": "yetersiz veri",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    full = backtest(series, cost_pct=cost, lam=lam)
    trials = []
    size = len(series) // folds
    for cut in range(1, folds):
        sub = series[:cut * size + size]
        if len(sub) < 300:
            continue
        r = backtest(sub, cost_pct=cost, lam=lam,
                     train_frac=max(0.3, 0.5 * cut / folds))
        if r.get("ran") and len(r["returns"]) >= 2:
            trials.append(np.asarray(r["returns"], dtype=float))
    if len(trials) < 2:
        return {"ok": True, "ran": False, "reason": "fold yetersiz",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    return {"ok": True, "ran": True, "cost_pct": round(cost, 6), "lambda": lam,
            "net_pct": full.get("net_pct"), "trades": full.get("trades"),
            "wins": full.get("wins"), "dsr": scientific.deflated_sharpe(trials),
            "pbo": scientific.pbo_cscv(trials),
            "verdict": "NO-GO", "go": False, "live_allowed": False}
