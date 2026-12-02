# -*- coding: utf-8 -*-
"""VERİ AKIŞI GECİKME İZLEME — ölçülebilir eşik + uyarı.

Meta ::ONAY14 ile onaylandı. Mevcut data_quality.staleness + auto_refresh
yaklaşımını tek eşikli, denetlenebilir bir ölçüme birleştirir.

Bu modül salt okunur; gerçek emir/ağ çağrısı YOK, NO-GO korunur.
"""

from __future__ import annotations

import time
from typing import Any

from ui import tr_candles

EXPECTED_DELAY_MIN = 15.0
WARN_MULTIPLIER = 1.5


def measure(last_bar_ts: Any, *, now: Any = None,
            expected_min: float = EXPECTED_DELAY_MIN) -> dict[str, Any]:
    """Son bar yaşına göre gecikme durumu."""
    try:
        ts = float(last_bar_ts)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "gecikme:veri_yok", "live_allowed": False}
    current = float(now) if now is not None else time.time()
    age_min = max(0.0, (current - ts) / 60.0) if ts > 0 else None
    if age_min is None:
        return {"ok": False, "reason": "gecikme:ts_yok", "live_allowed": False}
    warn_at = float(expected_min) * WARN_MULTIPLIER
    return {"ok": True, "age_min": round(age_min, 3),
            "expected_min": float(expected_min), "warn_at_min": round(warn_at, 3),
            "ok_delay": age_min <= warn_at,
            "warning": age_min > warn_at,
            "status": "TAZE" if age_min <= float(expected_min) else
                      ("GECIKMELİ" if age_min <= warn_at else "KRİTİK-GECİKME"),
            "live_allowed": False}


def monitor(samples: Any, *, expected_min: float = EXPECTED_DELAY_MIN) -> dict[str, Any]:
    """Gecikme örneklerinden maksimum ve eşik ihlali sayısı."""
    rows = [r for r in (samples or []) if isinstance(r, dict) and r.get("ok")]
    if not rows:
        return {"ok": False, "reason": "izleme:örnek_yok", "live_allowed": False}
    ages = [float(r.get("age_min", 0) or 0) for r in rows]
    warn_at = float(expected_min) * WARN_MULTIPLIER
    return {"ok": True, "samples": len(rows), "max_age_min": round(max(ages), 3),
            "breaches": sum(1 for a in ages if a > warn_at),
            "live_allowed": False}


def real_probe() -> dict[str, Any]:
    frame = tr_candles.fetch("BTC_TRY", "4h", 100)
    if frame is None or getattr(frame, "empty", True):
        return {"ok": False, "reason": "gecikme:veri_yok", "live_allowed": False}
    ts = frame.index[-1].timestamp() if hasattr(frame.index[-1], "timestamp") else None
    return measure(ts)


def audit() -> dict[str, Any]:
    r = real_probe()
    if not r["ok"]:
        return {"ok": True, "go": False, "verdict": "NO-GO",
                "status": "VERİ-YOK", "age_min": 0.0, "warning": False,
                "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "status": r["status"], "age_min": r["age_min"],
            "warning": r["warning"],
            "reason": ("gecikme izleme uyarı üretir; veri bayatsa karar güvenilmez "
                       "ama NO-GO korunur"),
            "live_allowed": False}
