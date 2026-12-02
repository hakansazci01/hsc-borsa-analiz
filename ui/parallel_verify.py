# -*- coding: utf-8 -*-
"""VERIFY PARALELLİESTİRME — pytest-xdist ile süre projeksiyonu.

Meta ::HATIRLAT45: 100 kontrolde verify ~18 dk, sınır 15 dk. Paralel workers
ile sınır altına inip inmeyeceği ölçülür.

NOT: xvfb/xdist kurulu değilse otomatik etkinleştirilmez; modül yalnızca
projeksiyon ve öneri üretir.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import importlib.util
from typing import Any

TARGET_MIN = 15.0


def xdist_available() -> bool:
    return importlib.util.find_spec("xdist") is not None


def estimate(total_minutes: float, workers: int, *, overhead: float = 0.12,
             startup_min: float = 0.3) -> dict[str, Any]:
    """Doğrusal hızlanma + overhead + başlangıç maliyeti."""
    try:
        t = float(total_minutes)
        w = int(workers)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "paralel:veri_yok", "live_allowed": False}
    if t <= 0 or w < 1 or w > 16 or not (0 <= float(overhead) < 1):
        return {"ok": False, "reason": "paralel:aralik_yok", "live_allowed": False}
    eff = w * (1.0 - float(overhead))
    projected = t / eff + float(startup_min)
    return {"ok": True, "workers": w, "serial_min": t,
            "projected_min": round(projected, 2),
            "speedup": round(t / projected, 3) if projected else None,
            "meets_target": projected <= TARGET_MIN,
            "live_allowed": False}


def recommend(total_minutes: float) -> dict[str, Any]:
    for w in (2, 4, 8, 12, 16):
        e = estimate(total_minutes, w)
        if e["ok"] and e["meets_target"]:
            return {"ok": True, "workers": w, "projected_min": e["projected_min"],
                    "xdist": xdist_available(), "live_allowed": False}
    return {"ok": True, "workers": None, "projected_min": None,
            "xdist": xdist_available(), "live_allowed": False}


def audit(total_minutes: float = 18.0) -> dict[str, Any]:
    r = recommend(total_minutes)
    e = estimate(total_minutes, r["workers"] or 1)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "workers": r["workers"], "projected_min": r["projected_min"],
            "xdist_available": r["xdist"],
            "serial_min": e.get("serial_min") if e["ok"] else None,
            "reason": ("paralellik verify süresini kısaltır; "
                       "karar vermez, NO-GO korunur"),
            "live_allowed": False}
