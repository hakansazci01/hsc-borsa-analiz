# -*- coding: utf-8 -*-
"""::DEV219 — Olasılık sıralamalı, parçalı sermaye rotasyonu (kağıt üstü).

Kullanıcı önerisi: sabit duran sermaye yerine, yükseliş olasılığı en
yüksek coini araştırıp parçalı al; olasılık düşünce satıp başka işleme
geç. Olasılık geçmiş veriden eğitilen basit modelle tahmin edilir;
eğitim/test ayrımı ve maliyet tur başına bir kez uygulanır.

Gerçek emir YOK, GO vermez.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ui import cost_aware_strategy as cas, fee_model, ml_filtre, order_gate
from ui import scientific


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -20, 20)))


def probabilities(series: dict[str, list[float]], *, train_frac: float = 0.6,
                  horizon: int = 6, fetch: Any = None) -> dict[str, np.ndarray]:
    """Her sembol için 'gelecek N barda pozitif getiri' olasılığı."""
    out: dict[str, np.ndarray] = {}
    for name, prices in series.items():
        p = np.asarray(prices, dtype=float)
        if len(p) < horizon + 60:
            continue
        x = ml_filtre.features(prices)
        y = np.zeros(len(p))
        y[:-horizon] = (p[horizon:] / p[:-horizon] - 1.0) > 0
        cut = int(len(p) * train_frac)
        # ::DEV219 — Getiriler ~1e-3 mertebesinde; sabit alpha=2.0 sinyali
        # tamamen ezerdi. Düzenlileştirmeyi özellik ölçeğine göre ölçekle.
        scale = float(np.trace(x[:cut].T @ x[:cut]) / x.shape[1])
        alpha = 1e-2 * scale + 1e-9
        beta = ml_filtre._ridge(x[:cut], y[:cut], alpha=alpha)
        out[name] = _sigmoid(x @ beta)
    return out


def backtest(series: dict[str, list[float]], *, cost_pct: float,
             top_k: int = 2, slices: int = 3, entry_p: float = 0.58,
             exit_p: float = 0.46, train_frac: float = 0.6) -> dict[str, Any]:
    if not series:
        return {"ok": True, "ran": False, "reason": "sembol yok"}
    n = min(len(v) for v in series.values())
    if n < 400:
        return {"ok": True, "ran": False, "reason": "yetersiz veri"}
    probs = probabilities({k: v[:n] for k, v in series.items()},
                          train_frac=train_frac)
    if not probs:
        return {"ok": True, "ran": False, "reason": "olasılık yok"}
    cut = int(n * train_frac)
    held: dict[str, dict[str, float]] = {}
    closed: list[float] = []
    for i in range(cut, n - 7):
        ranked = sorted(probs, key=lambda s: probs[s][i], reverse=True)
        targets = [s for s in ranked[:top_k] if probs[s][i] >= entry_p]
        # güncel getirileri biriktir ve olasılık düşen pozisyonları kapat
        for sym, pos in list(held.items()):
            price = series[sym][i]
            pos["acc"] += (price - pos["last"]) / pos["last"]
            pos["last"] = price
            if sym not in targets or probs[sym][i] < exit_p:
                # ::DEV219 — maliyet tur başına bir kez, kapanışta düşülür.
                closed.append(pos["acc"] - cost_pct / 100.0)
                del held[sym]
        # boşalan parça sayısı kadar en yüksek olasılıklıya gir
        slots = max(0, slices - len(held))
        for sym in targets:
            if slots <= 0:
                break
            if sym in held:
                continue
            price = series[sym][i]
            held[sym] = {"entry": price, "last": price, "acc": 0.0}
            slots -= 1
    wins = sum(1 for r in closed if r > 0)
    return {"ok": True, "ran": True, "trades": len(closed),
            "wins": wins, "returns": closed,
            "net_pct": round(float(np.sum(closed)) * 100, 6)}


def evaluate(series: dict[str, list[float]], *, cost_pct: float | None = None,
             folds: int = 6, **kwargs: Any) -> dict[str, Any]:
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "gerçek emir yolu açık",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    if cost_pct is None:
        cost_pct = float(fee_model.from_config().get(
            "round_trip_taker_pct", 0)) * 100.0
    full = backtest(series, cost_pct=cost_pct, **kwargs)
    if not full.get("ran"):
        return {**full, "verdict": "NO-GO", "go": False, "live_allowed": False}
    n = min(len(v) for v in series.values())
    trials = []
    for k in range(2, folds + 1):
        sub = {s: v[:int(n * k / folds)] for s, v in series.items()}
        r = backtest(sub, cost_pct=cost_pct, **kwargs)
        if r.get("ran") and len(r["returns"]) >= 2:
            trials.append(np.asarray(r["returns"], dtype=float))
    dsr = scientific.deflated_sharpe(trials) if len(trials) >= 2 else {
        "available": False, "reason": "fold yetersiz"}
    pbo = scientific.pbo_cscv(trials) if len(trials) >= 2 else {
        "available": False, "reason": "fold yetersiz"}
    return {"ok": True, "ran": True, "cost_pct": round(cost_pct, 4),
            "net_pct": full["net_pct"], "trades": full["trades"],
            "wins": full["wins"], "dsr": dsr, "pbo": pbo,
            "verdict": "NO-GO", "go": False, "live_allowed": False}
