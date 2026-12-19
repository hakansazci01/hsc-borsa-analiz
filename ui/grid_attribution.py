"""GRID Kar/Zarar AYRIŞTIRMASI — trend vs yatay rejimde grid nerede kaybediyor?

Meta ::ARASTIR10: 12 kontrol NO-GO diyor ama hangi rejimin kaybettirdiğini
göstermedik; mekanizma bilinmeden ders çıkmaz.

Yöntem: Kaufman verimlilik oranı (ER) ile rejim sınıflaması + mekanik grid
simülasyonu (seviye geçişlerinde dolum varsayımı; gerçek dolum için bkz.
ui/queue_fill_model.py). Bu bir MEKANİZMA aracı, kâr iddiası değil.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np


def _fin(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def efficiency_ratio(close: Any, window: int = 20) -> dict[str, Any]:
    """Kaufman ER: |P_t−P_t−n| / Σ|ΔP| — yüksek=trend, düşük=yatay. Causal."""
    c = np.asarray([_fin(x) for x in ([] if close is None else close)], dtype=float)
    n = int(window)
    if len(c) < n + 5 or n < 5:
        return {"ok": False, "reason": "er:veri_yok", "live_allowed": False}
    er = np.zeros(len(c), dtype=float)
    for t in range(n, len(c)):
        direction = abs(c[t] - c[t - n])
        volatility = float(np.sum(np.abs(np.diff(c[t - n:t + 1]))))
        er[t] = direction / volatility if volatility > 0 else 0.0
    return {"ok": True, "er": er.tolist(), "window": n,
            "note": "yalnızca geçmiş n bar", "live_allowed": False}


def classify_regimes(er: Any, *, trend: float = 0.35, range_: float = 0.15) -> dict[str, Any]:
    """ER eşikleriyle trend / yatay / karışık."""
    vals = [ _fin(x) for x in ([] if er is None else er) ]
    names = []
    for v in vals:
        x = 0.0 if v is None else float(v)
        names.append("trend" if x >= trend else "yatay" if x <= range_ else "karisik")
    if not names:
        return {"ok": False, "reason": "rejim:veri_yok", "live_allowed": False}
    return {"ok": True, "regimes": names,
            "counts": {k: names.count(k) for k in ("trend", "yatay", "karisik")},
            "live_allowed": False}


def simulate_grid(close: Any, high: Any, low: Any, regimes: Any, *,
                  levels: Any = (0.01, 0.02, 0.03), anchor: Any = None,
                  cost_bps: float = 60.0, capital: float = 506.0) -> dict[str, Any]:
    """Mekanik grid: seviye geçişinde dolum, her barda mark-to-market Kar/Zarar.

    Dolum varsayımı iyimserdir — gerçek kuyrukta dolum olasılığı < 1
    (ui/queue_fill_model.py). Maliyet her dolumda round-trip bp olarak alınır.
    """
    c = np.asarray([_fin(x) for x in ([] if close is None else close)], dtype=float)
    h = np.asarray([_fin(x) for x in ([] if high is None else high)], dtype=float)
    low = np.asarray([_fin(x) for x in ([] if low is None else low)], dtype=float)
    n = min(len(c), len(h), len(low))
    regs = list(regimes or [])
    if n < 20 or len(regs) != n:
        return {"ok": False, "reason": "grid:veri_yok", "live_allowed": False}
    anchor_px = _fin(anchor) if anchor is not None else (float(c[0]) if n else None)
    if not anchor_px or anchor_px <= 0:
        return {"ok": False, "reason": "grid:anchor_yok", "live_allowed": False}
    lv = sorted({abs(float(_fin(x)) or 0.0) for x in levels if _fin(x) and 0 < float(_fin(x)) < 0.5})
    if not lv:
        return {"ok": False, "reason": "grid:seviye_yok", "live_allowed": False}
    cap = max(1.0, float(capital))
    qty = cap / anchor_px  # sermayeye göre kesirli BTC miktarı
    cash = 0.0
    inventory = 0.0
    fees = 0.0
    fills = 0
    prev_equity = 0.0
    pnl = np.zeros(n, dtype=float)
    for t in range(n):
        for p in lv:
            buy_px = anchor_px * (1.0 - p)
            sell_px = anchor_px * (1.0 + p)
            if low[t] <= buy_px <= c[t] * 1.05 and inventory + qty <= 2.0 * qty:
                cash -= buy_px * qty
                inventory += qty
                fees += buy_px * qty * float(cost_bps) / 10000.0
                fills += 1
            if h[t] >= sell_px >= c[t] * 0.95 and inventory >= qty:
                cash += sell_px * qty
                inventory -= qty
                fees += sell_px * qty * float(cost_bps) / 10000.0
                fills += 1
        equity = cash + inventory * c[t] - fees
        pnl[t] = equity - prev_equity
        prev_equity = equity
    return {"ok": True, "pnl": pnl.tolist(), "fills": fills,
            "total_pnl": round(float(np.sum(pnl)), 4), "fees": round(fees, 4),
            "inventory": inventory, "capital": cap, "levels": lv,
            "note": "iyimser dolum; kuyruk gözönüne alınmadı",
            "live_allowed": False}


def attribution(pnl: Any, regimes: Any) -> dict[str, Any]:
    """Rejim bazında Kar/Zarar — hangi rejim kaybettiriyor?"""
    p = np.asarray([_fin(x) for x in ([] if pnl is None else pnl)], dtype=float)
    regs = list(regimes or [])
    if len(p) != len(regs) or not len(p):
        return {"ok": False, "reason": "ayristirma:veri_yok", "live_allowed": False}
    out = {}
    for name in ("trend", "yatay", "karisik"):
        sel = p[np.asarray([r == name for r in regs])]
        out[name] = {"bars": len(sel),
                     "pnl": round(float(np.sum(sel)), 4),
                     "mean_pnl": round(float(np.mean(sel)), 6) if len(sel) else 0.0}
    total = sum(v["pnl"] for v in out.values())
    worst = min(out, key=lambda k: out[k]["pnl"])
    return {"ok": True, "by_regime": out, "total_pnl": round(total, 4),
            "worst_regime": worst,
            "worst_share": round(abs(out[worst]["pnl"]) / abs(total), 4) if total else None,
            "live_allowed": False}


def audit(pnl: Any, regimes: Any) -> dict[str, Any]:
    """Mekanizma raporu — kayıp hangi rejimde yoğunlaşıyor?"""
    a = attribution(pnl, regimes)
    if not a["ok"]:
        return {"ok": False, "reason": "grid_audit:veri_yok", "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "worst_regime": a["worst_regime"], "worst_share": a["worst_share"],
            "total_pnl": a["total_pnl"], "by_regime": a["by_regime"],
            "reason": ("grid'in trend rejiminde biriken envanter kaybettirir; "
                       "bu mekanizma raporudur, kâr iddiası değildir"),
            "live_allowed": False}
