# -*- coding: utf-8 -*-
"""MFE / MAE — işlem başına maksimum lehte / aleyhte hareket.

Meta ::ONAY5 ile onaylandı. Kaynak: QuantMatrix trade analytics ("MFE and MAE
stored"), Rubicon trade journal ("entry context, exit context").

Bu modül ÖLÇÜM altyapısıdır; emir göndermez. Gerçek paper işlemi yoksa
sentetik örnek üzerinde mekanizmayı doğrular.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np


def excursion(high: Any, low: Any, entry: float, entry_idx: int,
              exit_idx: int, side: str = "long") -> dict[str, Any]:
    """Tek işlem için MFE/MAE (bp). side: long veya short."""
    try:
        e = float(entry)
        a, b = int(entry_idx), int(exit_idx)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "mfe:veri_yok", "live_allowed": False}
    if e <= 0 or b < a:
        return {"ok": False, "reason": "mfe:aralik_yok", "live_allowed": False}
    h = np.asarray([float(x) for x in (high or []) if _fin(x)], dtype=float)
    l = np.asarray([float(x) for x in (low or []) if _fin(x)], dtype=float)
    n = min(len(h), len(l))
    b = min(b, n - 1)
    if a >= n or b <= a:
        return {"ok": False, "reason": "mfe:bar_yok", "live_allowed": False}
    seg_h, seg_l = h[a:b + 1], l[a:b + 1]
    if str(side).lower().startswith("s"):
        fav = (e - float(seg_l.min())) / e * 10000.0
        adv = (float(seg_h.max()) - e) / e * 10000.0
    else:
        fav = (float(seg_h.max()) - e) / e * 10000.0
        adv = (e - float(seg_l.min())) / e * 10000.0
    return {"ok": True, "mfe_bps": round(max(0.0, fav), 4),
            "mae_bps": round(max(0.0, adv), 4),
            "bars": b - a + 1, "live_allowed": False}


def _fin(v: Any) -> bool:
    try:
        return math.isfinite(float(v))
    except (TypeError, ValueError):
        return False


def summarize(rows: Any) -> dict[str, Any]:
    vals = [r for r in (rows or []) if isinstance(r, dict) and r.get("ok")]
    if not vals:
        return {"ok": False, "reason": "ozet:veri_yok", "live_allowed": False}
    mfe = np.asarray([float(r["mfe_bps"]) for r in vals])
    mae = np.asarray([float(r["mae_bps"]) for r in vals])
    return {"ok": True, "trades": len(vals),
            "mean_mfe": round(float(np.mean(mfe)), 4),
            "mean_mae": round(float(np.mean(mae)), 4),
            "max_mae": round(float(np.max(mae)), 4),
            "mfe_mae_ratio": round(float(np.mean(mfe) / np.mean(mae)), 4)
                            if np.mean(mae) > 0 else None,
            "live_allowed": False}


def real_probe() -> dict[str, Any]:
    """Gerçek BTC_TRY 4h veride örnek bir long/side excursion hesaplar."""
    from ui import tr_candles
    f = tr_candles.fetch("BTC_TRY", "4h", 200)
    if f is None or getattr(f, "empty", True) or len(f) < 30:
        return {"ok": False, "reason": "mfe:veri_yok", "live_allowed": False}
    h, l, c = (f["High"].tolist(), f["Low"].tolist(), f["Close"].tolist())
    long_r = excursion(h, l, c[0], 0, len(c) - 1, "long")
    short_r = excursion(h, l, c[0], 0, len(c) - 1, "short")
    if not (long_r["ok"] and short_r["ok"]):
        return {"ok": False, "reason": "mfe:hesap_yok", "live_allowed": False}
    s = summarize([long_r, short_r])
    return {"ok": True, "long": long_r, "short": short_r,
            "summary": s, "live_allowed": False}


def audit() -> dict[str, Any]:
    r = real_probe()
    if not r["ok"]:
        return {"ok": True, "go": False, "verdict": "NO-GO",
                "reason": "MFE/MAE hesaplanamadı (veri yok), fail-closed",
                "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "trades": r["summary"]["trades"],
            "mean_mfe": r["summary"]["mean_mfe"],
            "mean_mae": r["summary"]["mean_mae"],
            "max_mae": r["summary"]["max_mae"],
            "reason": ("MFE/MAE kayıp dağılımını açıklar; ölçüm altyapısıdır, "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
