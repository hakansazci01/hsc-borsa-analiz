# -*- coding: utf-8 -*-
"""PORTFÖY RİSK METRİKLERİ — Meta ::DEV21 + Gemini.

Maliyet SONRASI NET serisinden max drawdown, yoğunlaşma ve volatilite.
Salt okunur matematik; emir YOK, secret YOK, NO-GO korunur.
GO kanıtı DEĞİLDİR — risk ölçer, karar vermez.
"""
from __future__ import annotations

import math
from typing import Any

from ui import decision_audit as da, portfolio as pf, run_history as rh


def _fin(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    x = float(v)
    return x if math.isfinite(x) else None


def max_drawdown(series: list[float]) -> float:
    """Kümülatif NET serisinin zirve-dip düşüşü (pozitif büyüklük)."""
    peak = 0.0
    cum = 0.0
    worst = 0.0
    for v in series:
        cum += v
        peak = max(peak, cum)
        worst = max(worst, peak - cum)
    return round(worst, 4)


def volatility(series: list[float]) -> float | None:
    if len(series) < 2:
        return None
    mean = sum(series) / len(series)
    var = sum((x - mean) ** 2 for x in series) / len(series)
    return round(math.sqrt(var), 4)


def concentration(by_symbol: list[dict[str, Any]]) -> dict[str, Any] | None:
    vals = []
    for row in by_symbol:
        net = _fin(row.get("net"))
        if net is not None:
            vals.append((str(row.get("symbol", "?")), abs(net)))
    total = sum(v for _, v in vals)
    if total <= 0 or not vals:
        return None
    sym, val = max(vals, key=lambda kv: kv[1])
    return {"symbol": sym, "share": round(val / total, 4)}


def metrics() -> dict[str, Any]:
    hist = rh.series()
    series = [float(p["net"]) for p in hist.get("points", [])
              if _fin(p.get("net")) is not None]
    port = pf.aggregate()
    by_symbol = port.get("by_symbol", []) if port.get("ok") else []
    conc = concentration(by_symbol)
    dd = max_drawdown(series)
    vol = volatility(series)
    net_total = port.get("net_total") if port.get("ok") else None
    return {"ok": True, "verdict": "NO-GO", "go": False,
            "samples": len(series),
            "max_drawdown": dd,
            "volatility": vol,
            "concentration": conc,
            "net_total": net_total,
            "risk_flags": ([
                "yuksek_drawdown" if dd > 50 else "",
                "tek_sembol_agirligi" if conc and conc["share"] > 0.8 else "",
                "yuksek_volatilite" if vol is not None and net_total is not None
                and vol > abs(float(net_total)) else "",
            ]),
            "reason": "risk metrikleri kanıttır; GO kanıtı değildir",
            "live_allowed": False}


def audit() -> dict[str, Any]:
    m = metrics()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "flags": [f for f in m["risk_flags"] if f],
            "live_allowed": False}
