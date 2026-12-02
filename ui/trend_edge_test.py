"""YENİ YÖN — BTC_TRY trend-following edge testi (salt okunur, maliyetli).

Grid/mean-reversion 5+ turda başarısız oldu. Bu modül tamamen farklı bir aileyi
(trend takibi) aynı gerçek veri ve aynı maliyet modeliyle sınar.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok — sadece NET.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ui import fee_corrected as fc


def _finite(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def ema(values: np.ndarray, period: int) -> np.ndarray:
    arr = np.asarray(values, dtype=float)
    alpha = 2.0 / (period + 1.0)
    out = np.empty_like(arr)
    out[0] = arr[0]
    for i in range(1, len(arr)):
        out[i] = alpha * arr[i] + (1.0 - alpha) * out[i - 1]
    return out


def trend_backtest(closes: Any, fast: int = 10, slow: int = 30,
                   bnb: bool = False) -> dict[str, Any]:
    arr = np.asarray([_finite(c) for c in (closes or []) if _finite(c) is not None], dtype=float)
    if len(arr) < slow + 5:
        return {"ok": False, "reason": "veri yetersiz", "live_allowed": False}
    f, s = ema(arr, fast), ema(arr, slow)
    position = 0
    entries: list[float] = []
    returns: list[float] = []
    cost = fc.corrected_cost(bnb)["round_trip_pct"] / 100.0  # yüzde -> kesir
    for i in range(slow, len(arr)):
        signal = 1 if f[i] > s[i] else 0
        if signal != position:
            if position == 1:
                gross = (arr[i] - entries[-1]) / entries[-1]
                returns.append(gross - cost)
            if signal == 1:
                entries.append(arr[i])
            position = signal
    if position == 1:
        gross = (arr[-1] - entries[-1]) / entries[-1]
        returns.append(gross - cost)
    n = len(returns)
    net = round(float(np.mean(returns)) * 100.0, 6) if n else None
    return {
        "ok": True, "trades": n, "net_pct": net,
        "expectancy_pct": net, "cost_pct": round(cost * 100, 4),
        "beats_hodl": None,
        "verdict": "NO-GO" if (net is None or net <= 0) else "GO-ADAYI",
        "live_allowed": False,
    }


def compare_with_hodl(trend: dict[str, Any], hodl_pct: Any) -> dict[str, Any]:
    h = _finite(hodl_pct)
    net = trend.get("net_pct")
    if h is None or net is None:
        return {"ok": False, "reason": "veri yok", "live_allowed": False}
    beats = bool(net > h and net > 0)
    return {"ok": True, "trend_net_pct": net, "hodl_pct": h,
            "excess_pct": round(net - h, 6), "beats_hodl": beats,
            "verdict": "NO-GO" if not beats else "GO-ADAYI",
            "live_allowed": False}
