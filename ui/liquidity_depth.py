# -*- coding: utf-8 -*-
"""LİKİDİTE DERİNLİĞİ — derinlik azalınca kayma ve dolma bozulması.

Meta ::HATIRLAT16: kuyruk ve maliyet modelleri derinliği sabit varsaydı.
ÖNEMLİ: Gerçek order-book/ms verimiz YOK (15dk gecikmeli OHLC). Bu modül
PARAMETRİK SENARYODUR — piyasa gözlemi değildir, kesin sayı iddiası yoktur.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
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


def depth_slippage(depth_multiplier: float, base_slippage_bps: float = 10.0,
                   participation: float = 0.0) -> dict[str, Any]:
    """Karekök etki: kayma ∝ 1/√derinlik, katılımla artar."""
    d, base, part = (_fin(x) for x in (depth_multiplier, base_slippage_bps, participation))
    if d is None or base is None or part is None or d <= 0 or base < 0 or part < 0:
        return {"ok": False, "reason": "derinlik_kayma:veri_yok", "live_allowed": False}
    slip = base / math.sqrt(float(d)) * (1.0 + float(part))
    return {"ok": True, "depth_multiplier": d, "slippage_bps": round(slip, 6),
            "multiple_of_base": round(slip / base, 6) if base > 0 else None,
            "note": "parametrik senaryo; gerçek order-book verisi yok",
            "live_allowed": False}


def depth_fill_probability(depth_multiplier: float, base_fill: float = 0.6) -> dict[str, Any]:
    """İnce defterde kuyruk hızlı erir ama fiyat kaçar → dolum belirsizleşir."""
    d, p = (_fin(x) for x in (depth_multiplier, base_fill))
    if d is None or p is None or d <= 0 or not (0 <= p <= 1):
        return {"ok": False, "reason": "derinlik_dolum:veri_yok", "live_allowed": False}
    # ılımlı model: dolum olasılığı √derinlik ile ölçeklenir
    prob = min(1.0, max(0.0, float(p) * math.sqrt(float(d))))
    return {"ok": True, "depth_multiplier": d, "fill_probability": round(prob, 6),
            "note": "parametrik senaryo; fiyat kaçışı ayrıca adverse seçimde",
            "live_allowed": False}


def depth_stress(gross_bps: float, *, base_slippage_bps: float = 10.0,
                 base_fill: float = 0.6, participation: float = 0.0,
                 levels: Any = (1.0, 0.5, 0.2, 0.1)) -> dict[str, Any]:
    """Derinlik kademelerinde kayma + dolum + beklenen net."""
    rows = []
    for d in levels:
        sl = depth_slippage(d, base_slippage_bps, participation)
        fp = depth_fill_probability(d, base_fill)
        if not (sl["ok"] and fp["ok"]):
            continue
        cost = 20.0 + sl["slippage_bps"]  # 2×komisyon + kayma (spread sabit)
        per_fill = float(gross_bps) - cost
        expected = fp["fill_probability"] * per_fill
        rows.append({"depth": float(d), "slippage_bps": sl["slippage_bps"],
                     "fill_probability": fp["fill_probability"],
                     "expected_net_bps": round(expected, 4)})
    if not rows:
        return {"ok": False, "reason": "derinlik_stres:veri_yok", "live_allowed": False}
    worst = min(rows, key=lambda r: r["expected_net_bps"])
    return {"ok": True, "rows": rows, "worst": worst,
            "live_allowed": False}


def audit(gross_bps: float, **kw: Any) -> dict[str, Any]:
    s = depth_stress(gross_bps, **kw)
    if not s["ok"]:
        return {"ok": False, "reason": "derinlik_audit:veri_yok", "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "worst_depth": s["worst"]["depth"],
            "worst_slippage_bps": s["worst"]["slippage_bps"],
            "worst_net_bps": s["worst"]["expected_net_bps"],
            "reason": ("derinlik çöküşü kaymayı artırır, beklenen neti düşürür; "
                       "parametrik senaryodur, alpha değildir"),
            "live_allowed": False}
