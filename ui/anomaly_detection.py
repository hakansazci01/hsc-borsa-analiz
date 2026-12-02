# -*- coding: utf-8 -*-
"""ANOMALİ TESPİTİ — hangi kontrol aniden değişti, neden?

Meta ::HATIRLAT58: 66 kontrol var; biri aniden değişirse fark edilmez.
Z-skoru tabanlı ani değişim tespiti + append-only kayıt.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

import numpy as np

from ui import auth

ANOMALY_FILENAME = "metric_snapshots.jsonl"
ANOMALY_PATH: Path | None = None
Z_THRESHOLD = 3.0
MIN_POINTS = 5


def _path() -> Path:
    return Path(ANOMALY_PATH) if ANOMALY_PATH is not None else Path(auth.USERS_DIR) / ANOMALY_FILENAME


def snapshot(metrics: Any) -> dict[str, Any]:
    """Metrik anlık görüntüsü kaydet (değerleri sınırlı uzunlukta tut)."""
    if not isinstance(metrics, dict) or not metrics:
        return {"ok": False, "reason": "anomali:veri_yok", "live_allowed": False}
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    clean = {}
    for k, v in metrics.items():
        try:
            clean[str(k)[:80]] = float(v)
        except (TypeError, ValueError):
            continue
    if not clean:
        return {"ok": False, "reason": "anomali:sayi_yok", "live_allowed": False}
    rec = {"id": uuid.uuid4().hex[:12], "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "ts": time.time(), "metrics": clean, "live_allowed": False}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "id": rec["id"], "live_allowed": False}


def read_snapshots(limit: int = 200) -> list[dict[str, Any]]:
    p = _path()
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out[-int(limit):]


def detect(records: Any = None, threshold: float = Z_THRESHOLD) -> dict[str, Any]:
    recs = list(records if records is not None else read_snapshots())
    if len(recs) < MIN_POINTS:
        return {"ok": False, "reason": "anomali:onceki_yok", "live_allowed": False}
    keys = set()
    for r in recs:
        keys |= set((r.get("metrics") or {}).keys())
    alerts = []
    for key in keys:
        series = [float(r.get("metrics", {}).get(key, np.nan)) for r in recs]
        if any(not np.isfinite(x) for x in series):
            continue
        hist = np.asarray(series[:-1], dtype=float)
        last = float(series[-1])
        if len(hist) < MIN_POINTS - 1 or float(np.std(hist)) == 0:
            continue
        z = (last - float(np.mean(hist))) / float(np.std(hist))
        if abs(z) >= float(threshold):
            alerts.append({"metric": key, "z": round(z, 3), "last": last,
                           "direction": "artış" if z > 0 else "düşüş"})
    return {"ok": True, "alerts": alerts, "n": len(alerts),
            "snapshots": len(recs), "live_allowed": False}


def audit(records: Any = None) -> dict[str, Any]:
    d = detect(records)
    if not d["ok"]:
        return {"ok": True, "go": False, "verdict": "NO-GO",
                "alerts": 0, "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "alerts": d["n"], "live_allowed": False}
