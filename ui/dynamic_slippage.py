# -*- coding: utf-8 -*-
"""DİNAMİK KAYMA — volatilite + derinlik + kuyruk + katılımla değişen kayma.

Meta ::HATIRLAT25: maliyet, kuyruk ve likidite ayrı ölçüldü ama kayma hâlâ
sabit. Bu modül hepsini TEK dinamik modelde birleştirir.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok. Parametrik senaryo.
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


def dynamic_slippage(base_bps: float = 10.0, *, vol_z: float = 0.0,
                     depth_multiplier: float = 1.0, participation: float = 0.0,
                     queue_ahead: float = 5.0, vol_k: float = 0.6,
                     queue_k: float = 0.1) -> dict[str, Any]:
    """Kayma = base × (1+kv·vol_z) × (1/√derinlik) × (1+katılım) × (1+kq/(Q+1))."""
    base, vz, d, part, q = (_fin(x) for x in (base_bps, vol_z, depth_multiplier,
                                               participation, queue_ahead))
    if any(x is None for x in (base, vz, d, part, q)) or base < 0 or d <= 0 or part < 0 or q < 0:
        return {"ok": False, "reason": "dinamik_kayma:veri_yok", "live_allowed": False}
    vol_factor = 1.0 + float(vol_k) * max(0.0, float(vz))
    depth_factor = 1.0 / math.sqrt(float(d))
    part_factor = 1.0 + float(part)
    queue_factor = 1.0 + float(queue_k) / (float(q) + 1.0)
    slip = float(base) * vol_factor * depth_factor * part_factor * queue_factor
    return {"ok": True, "slippage_bps": round(slip, 6),
            "base_bps": base, "vol_factor": round(vol_factor, 6),
            "depth_factor": round(depth_factor, 6),
            "participation_factor": round(part_factor, 6),
            "queue_factor": round(queue_factor, 6),
            "multiple_of_static": round(slip / base, 6) if base > 0 else None,
            "note": "parametrik senaryo; gerçek microstructure verisi yok",
            "live_allowed": False}


def compare_scenarios(gross_bps: float, *, base_bps: float = 10.0,
                      scenarios: Any = None) -> dict[str, Any]:
    """Sabit vs dinamik kayma senaryolarında net."""
    if scenarios is None:
        scenarios = (
            {"name": "sakin", "vol_z": 0.0, "depth": 1.0, "part": 0.0, "queue": 10.0},
            {"name": "volatil", "vol_z": 2.0, "depth": 1.0, "part": 0.1, "queue": 5.0},
            {"name": "ince_defter", "vol_z": 1.0, "depth": 0.2, "part": 0.2, "queue": 2.0},
            {"name": "kriz", "vol_z": 3.0, "depth": 0.1, "part": 0.3, "queue": 1.0},
        )
    rows = []
    for s in scenarios:
        d = dynamic_slippage(base_bps, vol_z=s.get("vol_z", 0),
                             depth_multiplier=s.get("depth", 1),
                             participation=s.get("part", 0),
                             queue_ahead=s.get("queue", 5))
        if not d["ok"]:
            continue
        static_net = float(gross_bps) - (20.0 + base_bps * 2.0)  # 2×komisyon + 2×sabit kayma
        dynamic_net = float(gross_bps) - (20.0 + 2.0 * d["slippage_bps"])
        rows.append({"name": s.get("name", "?"), "slippage_bps": d["slippage_bps"],
                     "static_net": round(static_net, 4),
                     "dynamic_net": round(dynamic_net, 4)})
    if not rows:
        return {"ok": False, "reason": "senaryo:veri_yok", "live_allowed": False}
    worst = min(rows, key=lambda r: r["dynamic_net"])
    return {"ok": True, "rows": rows, "worst": worst, "live_allowed": False}


def audit(gross_bps: float, **kw: Any) -> dict[str, Any]:
    c = compare_scenarios(gross_bps, **kw)
    if not c["ok"]:
        return {"ok": False, "reason": "audit:veri_yok", "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "worst_scenario": c["worst"]["name"],
            "worst_slippage_bps": c["worst"]["slippage_bps"],
            "worst_net_bps": c["worst"]["dynamic_net"],
            "reason": ("dinamik kayma statik varsayımı bozar, neti düşürür; "
                       "parametrik senaryodur, alpha değildir"),
            "live_allowed": False}
