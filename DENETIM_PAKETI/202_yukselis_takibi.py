# -*- coding: utf-8 -*-
"""::DEV220 — Olasılıkla gir, yükselişte tut, düşüş öngörüsünde sat.

Kullanıcı isteği: "kâr olasılığı en yüksek coine yatırım yap, yükseliş
yapıyorsa elleme, düşme olacağını görünce sat." Bu modül bunu kağıt üstünde
uygular:

- Giriş: yukarı olasılığı entry_p üzerinde olan ilk top_k coin.
- Tutma: yükseliş sürerken ATR tabanlı izleyen stop ile pozisyon korunur;
  küçük olasılık dalgalanmaları satış tetiklemez.
- Çıkış: düşüş öngörüsü (yumuşatılmış yukarı olasılığı down_p altına düşer)
  veya izleyen stopun kırılması.
- Maliyet her turda BİR kez düşülür.

Gerçek emir YOK, GO vermez.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ui import fee_model, olasilik_portfoy as op, order_gate
from ui import scientific, trailing_strategy as ts


def _atr(prices: list[float]) -> list[float]:
    return ts.atr_pct(prices)


def backtest(series: dict[str, list[float]], *, cost_pct: float,
             entry_p: float = 0.56, down_p: float = 0.49, smooth: int = 3,
             trail_atr: float = 2.0, slices: int = 2, top_k: int = 2,
             train_frac: float = 0.6) -> dict[str, Any]:
    if not series:
        return {"ok": True, "ran": False, "reason": "sembol yok"}
    n = min(len(v) for v in series.values())
    if n < 400:
        return {"ok": True, "ran": False, "reason": "yetersiz veri"}
    sub = {k: v[:n] for k, v in series.items()}
    probs = op.probabilities(sub, train_frac=train_frac)
    if not probs:
        return {"ok": True, "ran": False, "reason": "olasılık yok"}
    cut = int(n * train_frac)
    atrs = {s: _atr(v) for s, v in sub.items()}
    held: dict[str, dict[str, float]] = {}
    closed: list[float] = []

    for i in range(cut, n - 1):
        # Pozisyonları güncelle; yükselişte elleme, düşüş öngörüsünde sat.
        for sym, pos in list(held.items()):
            price = sub[sym][i]
            pos["acc"] += (price - pos["last"]) / pos["last"]
            pos["last"] = price
            pos["peak"] = max(pos["peak"], price)
            recent = probs[sym][max(cut, i - smooth + 1):i + 1]
            down_forecast = float(np.mean(recent)) < down_p
            stop = pos["peak"] * (1.0 - trail_atr * atrs[sym][max(0, i - 1)] / 100.0)
            if down_forecast or price <= stop:
                closed.append(pos["acc"] - cost_pct / 100.0)
                del held[sym]

        # Boşalan dilim kadar en yüksek olasılıklıya gir.
        slots = max(0, slices - len(held))
        ranked = sorted(probs, key=lambda s: probs[s][i], reverse=True)[:top_k]
        for sym in ranked:
            if slots <= 0:
                break
            if sym in held or probs[sym][i] < entry_p:
                continue
            price = sub[sym][i]
            held[sym] = {"entry": price, "last": price,
                         "peak": price, "acc": 0.0}
            slots -= 1

    # Test sonunda açık pozisyonları kapat (son fiyattan).
    for sym, pos in list(held.items()):
        price = sub[sym][n - 1]
        pos["acc"] += (price - pos["last"]) / pos["last"]
        closed.append(pos["acc"] - cost_pct / 100.0)

    arr = np.asarray(closed, dtype=float)
    return {"ok": True, "ran": True, "returns": closed,
            "trades": len(closed), "wins": int(np.sum(arr > 0)) if len(arr) else 0,
            "losses": int(np.sum(arr <= 0)) if len(arr) else 0,
            "net_pct": round(float(np.sum(arr)) * 100, 6)}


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
    trials: list[np.ndarray] = []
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
            "wins": full["wins"], "losses": full["losses"],
            "dsr": dsr, "pbo": pbo,
            "verdict": "NO-GO", "go": False, "live_allowed": False}
