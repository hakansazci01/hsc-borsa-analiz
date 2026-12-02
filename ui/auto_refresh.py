# -*- coding: utf-8 -*-
"""OTOMATİK TAZELEME — yeni bar gelince kanıtların tazeliğini kontrol et.

Meta ::HATIRLAT29: veri gelince kontroller elle tazelenirse eski kanıtla yeni
karar verilir. Bu modül bar imzası değişimini algılar ve tazelik durumu üretir.

HARD RULES: emir YOK, ağ YOK (mevcut veri katmanı), canlı izin YOK.
"""

from __future__ import annotations

import time
from typing import Any


def bar_signature(close: Any) -> dict[str, Any]:
    """Son barın fiyatı + bar sayısı → imza."""
    vals = []
    for x in ([] if close is None else close):
        try:
            v = float(x)
        except (TypeError, ValueError):
            continue
        if v > 0:
            vals.append(v)
    if len(vals) < 10:
        return {"ok": False, "reason": "imza:veri_yok", "live_allowed": False}
    return {"ok": True, "count": len(vals), "last": round(vals[-1], 8),
            "signature": f"{len(vals)}:{vals[-1]:.8f}", "live_allowed": False}


def should_refresh(previous: Any, current: Any) -> dict[str, Any]:
    """Önceki imza ile yeni imza farklıysa tazeleme gerekir."""
    if not isinstance(previous, dict) or not isinstance(current, dict):
        return {"ok": False, "reason": "tazeleme:veri_yok", "live_allowed": False}
    old = str(previous.get("signature", ""))
    new = str(current.get("signature", ""))
    changed = bool(old and new and old != new)
    return {"ok": True, "changed": changed, "old": old, "new": new,
            "live_allowed": False}


def freshness(previous: Any, current: Any, *, max_age_sec: float = 900.0) -> dict[str, Any]:
    """Kanıt taze mi? (yeni bar veya 15 dk yaş)."""
    ch = should_refresh(previous, current)
    if not ch["ok"]:
        return ch
    ts = float(previous.get("ts", 0) or 0) if isinstance(previous, dict) else 0.0
    age = time.time() - ts if ts else None
    stale = bool(ch["changed"] or (age is not None and age > float(max_age_sec)))
    return {"ok": True, "stale": stale, "changed": ch["changed"],
            "age_sec": None if age is None else round(age, 1),
            "status": "TAZELENMELİ" if stale else "TAZE",
            "live_allowed": False}


def audit(previous: Any, current: Any) -> dict[str, Any]:
    f = freshness(previous, current)
    if not f["ok"]:
        return {"ok": False, "reason": "audit:veri_yok", "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "status": f["status"], "stale": f["stale"],
            "reason": ("otomatik tazeleme kanıt livedığını sağlar; "
                       "karar vermez, NO-GO korunur"),
            "live_allowed": False}
