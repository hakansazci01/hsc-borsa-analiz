# -*- coding: utf-8 -*-
"""::DEV207 — Purged walk-forward + dokunulmamış holdout doğrulaması.

Parametreler yalnızca eğitim bölümünde seçilir; embargo ile aray açılır;
kazanan parametre hiç görülmemiş holdout'ta ölçülür. Amaç: DEV206'da
görünen pozitif netin gerçek kenar mı, aşırı uyum mu olduğunu ayırmak.

Gerçek emir YOK; GO vermez.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ui import order_gate, scientific, trailing_strategy as ts

HOLDOUT = 0.20
EMBARGO = 48
PARAMS = [(lam, trail) for lam in (2.0, 3.0)
          for trail in (1.5, 2.0, 3.0)]


def purged_folds(n: int, folds: int = 6, embargo: int = EMBARGO
                 ) -> list[tuple[int, int]]:
    """(train_end, test_start) çiftleri; arada `embargo` bar boşluk."""
    if n < 200:
        return []
    size = n // max(2, folds)
    out: list[tuple[int, int]] = []
    for i in range(1, folds):
        test_start = i * size
        train_end = max(1, test_start - embargo)
        test_end = min(n, test_start + size)
        if test_end - test_start < 20 or train_end < 60:
            continue
        out.append((train_end, test_end))
    return out


def validate(prices: list[float], *, holdout: float = HOLDOUT,
             folds: int = 6) -> dict[str, Any]:
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "gerçek emir yolu açık",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    series = [float(x) for x in prices if float(x) > 0]
    if len(series) < 600:
        return {"ok": True, "ran": False, "reason": "yetersiz veri",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    cut = int(len(series) * (1 - holdout))
    train = series[:max(400, cut - EMBARGO)]
    hold = series[cut:]
    if len(hold) < 120:
        return {"ok": True, "ran": False, "reason": "holdout yetersiz",
                "verdict": "NO-GO", "go": False, "live_allowed": False}

    # parametre seçimi SADECE eğitimde
    scored = []
    for lam, trail in PARAMS:
        r = ts.backtest(train, cost_pct=0.6, lam=lam, trail_atr=trail)
        if r.get("ran"):
            scored.append((float(r["net_pct"]), lam, trail))
    if not scored:
        return {"ok": True, "ran": False, "reason": "eğitim adayı yok",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    scored.sort(reverse=True)
    best_net, best_lam, best_trail = scored[0]

    # holdout: purged fold'lar + tek sonuç
    trials: list[np.ndarray] = []
    for train_end, test_end in purged_folds(len(hold), folds=folds):
        chunk = hold[:test_end]
        r = ts.backtest(chunk, cost_pct=0.6, lam=best_lam,
                        trail_atr=best_trail)
        if r.get("ran"):
            trials.append(np.asarray(r["returns"], dtype=float))
    final = ts.backtest(hold, cost_pct=0.6, lam=best_lam,
                        trail_atr=best_trail)
    dsr = scientific.deflated_sharpe(trials) if len(trials) >= 2 else {
        "available": False, "reason": "fold yetersiz"}
    pbo = scientific.pbo_cscv(trials) if len(trials) >= 2 else {
        "available": False, "reason": "fold yetersiz"}
    dsr_v = float(dsr.get("dsr") or 0)
    pbo_v = float(pbo.get("pbo") or 1)
    passes = (float(final.get("net_pct") or 0) > 0
              and int(final.get("trades") or 0) >= 30
              and dsr_v >= 0.95 and pbo_v < 0.1)
    return {"ok": True, "ran": True,
            "train_bars": len(train), "holdout_bars": len(hold),
            "selected_lambda": best_lam, "selected_trail": best_trail,
            "train_net_pct": round(best_net, 6),
            "holdout_net_pct": final.get("net_pct"),
            "holdout_trades": final.get("trades"),
            "holdout_folds": len(trials),
            "dsr": dsr, "pbo": pbo,
            "passes": passes,
            "verdict": "NO-GO", "go": False, "live_allowed": False}
