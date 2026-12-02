# -*- coding: utf-8 -*-
"""VERİ SAĞLAYICI — ücretsiz gecikmeli vs ücretli gerçek zamanlı maliyet/fayda.

Meta ::HATIRLAT15: 26 kontrol ücretsiz veriyle yapıldı; ücretli veri NO-GO'yu
değiştirir mi? Kural: edge sıfırsa gecikme azaltımı edge YARATAMAZ (0×k=0).

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok. Senaryo analizi.
"""

from __future__ import annotations

import math
from typing import Any


def _fin(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def decayed_edge(edge_bps: float, latency_bars: float,
                 half_life_bars: float = 7.0) -> dict[str, Any]:
    """Üstel bozunma: E(latency) = E0 · 2^(−latency/half_life)."""
    e0, lat, hl = (_fin(x) for x in (edge_bps, latency_bars, half_life_bars))
    if any(x is None for x in (e0, lat, hl)) or lat < 0 or hl <= 0:
        return {"ok": False, "reason": "bozunma:veri_yok", "live_allowed": False}
    factor = 2.0 ** (-float(lat) / float(hl))
    return {"ok": True, "edge_bps": round(e0, 6), "latency_bars": lat,
            "half_life_bars": hl, "decay_factor": round(factor, 6),
            "edge_after_latency": round(e0 * factor, 6),
            "live_allowed": False}


def cost_benefit(edge_bps: float, *, free_latency_bars: float = 1.0,
                 paid_latency_bars: float = 0.0, half_life_bars: float = 7.0,
                 trades_per_month: int = 100, monthly_fee: float = 500.0,
                 cost_bps: float = 60.0) -> dict[str, Any]:
    """Ücretsiz vs ücretli aylık net fark."""
    f = decayed_edge(edge_bps, free_latency_bars, half_life_bars)
    p = decayed_edge(edge_bps, paid_latency_bars, half_life_bars)
    if not (f["ok"] and p["ok"]):
        return {"ok": False, "reason": "maliyet_fayda:veri_yok", "live_allowed": False}
    n = int(trades_per_month)
    fee = float(monthly_fee)
    per = float(cost_bps)
    free_total = n * (f["edge_after_latency"] - per) / 10000.0 * 506.0
    paid_total = n * (p["edge_after_latency"] - per) / 10000.0 * 506.0 - fee
    return {"ok": True, "free_edge_bps": f["edge_after_latency"],
            "paid_edge_bps": p["edge_after_latency"],
            "free_net_month": round(free_total, 4), "paid_net_month": round(paid_total, 4),
            "gain": round(paid_total - free_total, 4),
            "worth_it": paid_total > free_total,
            "live_allowed": False}


def breakeven_edge(*, free_latency_bars: float = 1.0, paid_latency_bars: float = 0.0,
                   half_life_bars: float = 7.0, trades_per_month: int = 100,
                   monthly_fee: float = 500.0) -> dict[str, Any]:
    """Ücretli verinin kazanmaya değer olması için gereken E0 (bp)."""
    a = 2.0 ** (-float(free_latency_bars) / float(half_life_bars))
    b = 2.0 ** (-float(paid_latency_bars) / float(half_life_bars))
    delta = b - a
    if delta <= 0 or trades_per_month <= 0:
        return {"ok": False, "reason": "bozulma:veri_yok", "live_allowed": False}
    # (E0·delta/10000)·506·n = fee  → E0 = fee·10000/(delta·506·n)
    e0 = float(monthly_fee) * 10000.0 / (delta * 506.0 * int(trades_per_month))
    return {"ok": True, "required_edge_bps": round(e0, 4),
            "note": "bu kadar brüt edge yoksa ücretli veri boşa para",
            "live_allowed": False}


def audit(edge_bps: float, **kw: Any) -> dict[str, Any]:
    """E0≈0 ise ücretli veri NO-GO'yu kırmaz."""
    c = cost_benefit(edge_bps, **kw)
    if not c["ok"]:
        return {"ok": False, "reason": "saglayici_audit:veri_yok", "live_allowed": False}
    be = breakeven_edge(**{k: v for k, v in kw.items()
                          if k in ("free_latency_bars", "paid_latency_bars",
                                   "half_life_bars", "trades_per_month", "monthly_fee")})
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "free_net_month": c["free_net_month"], "paid_net_month": c["paid_net_month"],
            "gain": c["gain"], "worth_it": c["worth_it"],
            "required_edge_bps": be.get("required_edge_bps") if be["ok"] else None,
            "reason": ("edge yoksa gecikme azaltımı edge yaratmaz; "
                       "ücretli veri maliyet-faydası alpha değildir"),
            "live_allowed": False}
