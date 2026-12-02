# -*- coding: utf-8 -*-
"""ÖNGÖRÜCÜ BAKIM — hangi kontrol yakında bozulacak, erken uyarı.

Meta ::HATIRLAT59: anomali tespiti var ama öngörü yok; bozulmadan önce uyarı
verilmezse sistem durur. Doğrusal trend + eşik ile risk skoru.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from ui import anomaly_detection as ad, crash_report as cr

RISK_THRESHOLD = 0.6


def forecast(series: Any, horizon: int = 1) -> dict[str, Any]:
    """Son N değerden doğrusal trend ile bir sonraki değeri tahmin et."""
    vals = []
    for x in (series or []):
        try:
            vals.append(float(x))
        except (TypeError, ValueError):
            continue
    if len(vals) < 4:
        return {"ok": False, "reason": "ongoru:veri_yok", "live_allowed": False}
    y = np.asarray(vals, dtype=float)
    t = np.arange(len(y), dtype=float)
    slope, intercept = np.polyfit(t, y, 1)
    predicted = float(slope * (len(y) - 1 + int(horizon)) + intercept)
    risk = min(1.0, max(0.0, predicted / 10.0)) if predicted > 0 else 0.0
    return {"ok": True, "slope": round(float(slope), 6),
            "predicted": round(predicted, 4),
            "risk": round(risk, 4), "warning": risk >= RISK_THRESHOLD,
            "live_allowed": False}


def audit() -> dict[str, Any]:
    crashes = cr.read_crashes(100)
    snaps = ad.read_snapshots(100)
    # saatlik çökme sayısı serisi (kabuk: snapshot sayısı ≈ gözlem penceresi)
    buckets: list[int] = []
    if crashes:
        buckets = [0] * min(10, max(2, len(crashes)))
        for i, r in enumerate(crashes[-len(buckets):]):
            buckets[i % len(buckets)] += 1
    f = forecast(buckets if buckets else [0, 0, 0, 0])
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "snapshots": len(snaps), "crashes": len(crashes),
            "risk": f.get("risk") if f["ok"] else None,
            "warning": f.get("warning", False) if f["ok"] else False,
            "reason": ("önɡörücü bakım arıza riskini azaltır; "
                       "karar vermez, NO-GO korunur"),
            "live_allowed": False}
