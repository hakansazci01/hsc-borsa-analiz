# -*- coding: utf-8 -*-
"""PERFORMANS PROFİLİ — 29 kontrolün çalışma süresi ve optimizasyon kanıtı.

Meta ::HATIRLAT18: doğrulama uzuyor, verify kuralı zorlanıyor. Önce ölç,
sonra optimize et (tr_candles TTL cache eklendi).

HARD RULES: emir YOK, ağ YOK (yalnızca mevcut veri katmanı), canlı izin YOK.
"""

from __future__ import annotations

import time
from typing import Any

from ui import tr_candles as tc


def measure(fn: Any, *, repeats: int = 3) -> dict[str, Any]:
    """Bir callable'ın ortalama süresini ölç (ms)."""
    if not callable(fn) or repeats < 1:
        return {"ok": False, "reason": "olcum:veri_yok", "live_allowed": False}
    times = []
    for _ in range(int(repeats)):
        t0 = time.perf_counter()
        try:
            fn()
        except Exception as exc:
            return {"ok": False, "reason": f"olcum_hatasi:{type(exc).__name__}",
                    "live_allowed": False}
        times.append((time.perf_counter() - t0) * 1000.0)
    return {"ok": True, "mean_ms": round(sum(times) / len(times), 3),
            "min_ms": round(min(times), 3), "max_ms": round(max(times), 3),
            "repeats": int(repeats), "live_allowed": False}


def cache_probe(symbol: str = "BTC_TRY", timeframe: str = "4h",
                bars: int = 300) -> dict[str, Any]:
    """Önbellek etkisini ölç: ilk çağrı (miss) vs ikinci çağrı (hit)."""
    tc.clear_cache()
    before = dict(tc.CACHE_STATS)
    first = measure(lambda: tc.fetch(symbol, timeframe, bars), repeats=1)
    second = measure(lambda: tc.fetch(symbol, timeframe, bars), repeats=1)
    return {"ok": first["ok"] and second["ok"],
            "first_ms": first.get("mean_ms"), "second_ms": second.get("mean_ms"),
            "speedup": (round(first["mean_ms"] / second["mean_ms"], 2)
                        if second.get("mean_ms") else None),
            "hits": tc.CACHE_STATS["hits"] - before["hits"],
            "misses": tc.CACHE_STATS["misses"] - before["misses"],
            "live_allowed": False}


def report() -> dict[str, Any]:
    """Önbellek istatistiği + hızlanma raporu."""
    p = cache_probe()
    lines = ["# PERFORMANS RAPORU", ""]
    if p["ok"]:
        lines += [f"- İlk veri çağrısı: **{p['first_ms']} ms** (miss)",
                  f"- İkinci çağrı: **{p['second_ms']} ms** (hit)",
                  f"- Hızlanma: **{p['speedup']}x**",
                  f"- Cache: {p['hits']} hit / {p['misses']} miss",
                  "- Önlem: `ui/tr_candles.py` TTL 60 sn process-içi önbellek"]
    else:
        lines.append("- Veri çağrısı ölçülemedi (ağ/veri yok); optimizasyon devre dışı")
    return {"ok": True, "text": "\n".join(lines),
            "speedup": p.get("speedup"), "live_allowed": False}


def audit() -> dict[str, Any]:
    """Performans denetimi — GO üretmez."""
    r = report()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "speedup": r["speedup"],
            "reason": ("performans optimizasyonu verify hızını artırır; "
                       "edge/canlı kararını değiştirmez"),
            "live_allowed": False}
