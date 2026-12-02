"""KUYRUK POZİSYONU + DOLMA OLASILIĞI — grid backtest'in 'her emir doldu' hatası.

Meta ::ARASTIR7: grid backtest limit emrin dolduğunu varsayar; gerçekte dolmayan
emirler kârı düşürür, dolan emirler de aleyhe seçilir (bkz. ui/adverse_selection.py,
232.897 Binance maker emri).

Bu modül mevcut OLS dolum olasılığını KUYRUK DİNAMİĞİYLE genişletir:
    önündeki kuyruk Q, gelen emir akışı λ, iptal oranı θ, ufuk T
    P(dolma) = 1 − exp(−max(0, λ−θ)·T/(Q+1))
ve backtest'i düzeltir: varsayılan fill_ratio=1.0 gerçekte < 1.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok. Parametreler
duyarlılık analizidir; emir defteri verimiz yok (15dk gecikmeli OHLC).
"""

from __future__ import annotations

import math
from typing import Any

from ui import adverse_selection as adv


def _fin(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def queue_fill_probability(queue_ahead: Any, arrival_rate: Any,
                           cancel_rate: Any = 0.0, horizon_bars: Any = 1.0) -> dict[str, Any]:
    """Kuyruk tükenme olasılığı — net gelen akış önündeki kuyruğu yer."""
    q = _fin(queue_ahead)
    lam = _fin(arrival_rate)
    theta = _fin(cancel_rate)
    tau = _fin(horizon_bars)
    if q is None or lam is None or q < 0 or lam < 0:
        return {"ok": False, "reason": "kuyruk:veri_yok", "live_allowed": False}
    theta = 0.0 if theta is None else max(0.0, theta)
    tau = 1.0 if tau is None else max(0.0, tau)
    net = max(0.0, lam - theta)
    p = 1.0 - math.exp(-net * tau / (q + 1.0))
    return {"ok": True, "queue_ahead": q, "net_rate": round(net, 6),
            "horizon_bars": tau, "fill_probability": round(min(1.0, max(0.0, p)), 6),
            "note": "iptal/akış oranları duyarlılık parametresidir (emir defteri yok)",
            "live_allowed": False}


def conditional_fill(base_p: float, toxicity: float = 0.5) -> dict[str, Any]:
    """Dolum aleyhe harekette daha olası — koşullu dolum oranları."""
    p = _fin(base_p)
    tox = _fin(toxicity)
    if p is None or tox is None or not (0 <= p <= 1) or not (0 <= tox <= 1):
        return {"ok": False, "reason": "kosullu_dolum:veri_yok", "live_allowed": False}
    adverse = min(1.0, p * (1.0 + tox))
    favorable = max(0.0, p * (1.0 - tox))
    return {"ok": True, "p_adverse": round(adverse, 6),
            "p_favorable": round(favorable, 6),
            "selection_ratio": round(adverse / favorable, 4) if favorable > 0 else None,
            "live_allowed": False}


def backtest_correction(gross_bps: float, *, assumed_fill: float = 1.0,
                        actual_fill: float = 1.0, cost_bps: float = 60.0,
                        drift_bps: float = adv.DRIFT_BPS_GROSS) -> dict[str, Any]:
    """Backtest'in varsayılan dolum varsayımının kârı nasıl abarttığını gösterir."""
    g, af, ac, c, d = (_fin(x) for x in (gross_bps, assumed_fill, actual_fill,
                                          cost_bps, drift_bps))
    if any(x is None for x in (g, af, ac, c, d)) or af <= 0:
        return {"ok": False, "reason": "duzeltme:veri_yok", "live_allowed": False}
    backtest_net = af * (g - c)
    real_net = ac * (g - c + d)  # dolum başına aleyhe sürüklenme
    overstatement = backtest_net - real_net
    return {"ok": True, "backtest_net_bps": round(backtest_net, 4),
            "real_net_bps": round(real_net, 4),
            "overstatement_bps": round(overstatement, 4),
            "verdict": "NO-GO" if real_net <= 0 else "GO-adayı",
            "note": "GO-adayı bile tek başına GO değil; 4 kapı ayrıca gerekir",
            "live_allowed": False}


def audit(gross_bps: float, queue_ahead: Any, arrival_rate: Any,
          *, cancel_rate: Any = 0.0, horizon_bars: Any = 1.0,
          toxicity: float = 0.5, cost_bps: float = 60.0) -> dict[str, Any]:
    """Birleşik denetim — kuyruk + koşullu dolum + backtest düzeltmesi."""
    qf = queue_fill_probability(queue_ahead, arrival_rate, cancel_rate, horizon_bars)
    if not qf["ok"]:
        return {"ok": False, "reason": "audit:veri_yok", "live_allowed": False}
    p = qf["fill_probability"]
    cond = conditional_fill(p, toxicity)
    ratio = cond.get("selection_ratio")
    drift = adv.DRIFT_BPS_GROSS * (1.0 + float(toxicity)) if ratio else adv.DRIFT_BPS_GROSS
    fixed = backtest_correction(gross_bps, actual_fill=p, cost_bps=cost_bps, drift_bps=drift)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "fill_probability": p,
            "selection_ratio": ratio,
            "backtest_net_bps": fixed["backtest_net_bps"],
            "real_net_bps": fixed["real_net_bps"],
            "overstatement_bps": fixed["overstatement_bps"],
            "reason": ("backtest dolum varsayımı gerçek dolumu abartır; "
                       "kuyruk + aleyhe seçim net sonucu düşürür"),
            "live_allowed": False}
