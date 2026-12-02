# -*- coding: utf-8 -*-
"""KAYNAK KULLANIMI — 45 kontrolün bellek/CPU maliyeti ve mobil pil etkisi.

Meta ::HATIRLAT37: APK mobilde çalışıyor; 45 kontrol ağırlaşırsa kullanılamaz.
Ölçmeden optimizasyon yapılmaz. Bu modül ölçüm + sınıflandırma sağlar.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import time
import tracemalloc
from typing import Any


def measure(fn: Any, *, repeats: int = 2) -> dict[str, Any]:
    """Bir callable'ın süresi ve tepe belleği (cross-platform)."""
    if not callable(fn) or repeats < 1:
        return {"ok": False, "reason": "kaynak:veri_yok", "live_allowed": False}
    times = []
    peaks = []
    for _ in range(int(repeats)):
        tracemalloc.start()
        t0 = time.perf_counter()
        try:
            fn()
        except Exception as exc:
            tracemalloc.stop()
            return {"ok": False, "reason": f"kaynak_hatasi:{type(exc).__name__}",
                    "live_allowed": False}
        times.append((time.perf_counter() - t0) * 1000.0)
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        peaks.append(peak / 1024.0)
    return {"ok": True, "mean_ms": round(sum(times) / len(times), 3),
            "peak_kb": round(max(peaks), 2), "repeats": int(repeats),
            "live_allowed": False}


def battery_class(ms_per_cycle: float, cycles_per_hour: float = 60.0) -> dict[str, Any]:
    """Kab PIL sınıfı: ms × döngü/saat → düşük/orta/yüksek."""
    ms, cph = (_safe(x) for x in (ms_per_cycle, cycles_per_hour))
    if ms is None or cph is None or ms < 0 or cph < 0:
        return {"ok": False, "reason": "pil:veri_yok", "live_allowed": False}
    load_ms_per_hour = ms * cph
    cls = "düşük" if load_ms_per_hour < 5000 else "orta" if load_ms_per_hour < 60000 else "yüksek"
    return {"ok": True, "load_ms_per_hour": round(load_ms_per_hour, 1),
            "class": cls, "live_allowed": False}


def _safe(v: Any) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x and abs(x) != float("inf") else None


def audit(fn: Any = None, *, cycles_per_hour: float = 60.0) -> dict[str, Any]:
    m = measure(fn or (lambda: sum(range(1000))))
    if not m["ok"]:
        return {"ok": False, "reason": "kaynak_audit:veri_yok", "live_allowed": False}
    b = battery_class(m["mean_ms"], cycles_per_hour)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "mean_ms": m["mean_ms"], "peak_kb": m["peak_kb"],
            "battery_class": b.get("class") if b["ok"] else None,
            "reason": ("kaynak ölçümü optimizasyon içindir; "
                       "karar vermez, NO-GO korunur"),
            "live_allowed": False}
