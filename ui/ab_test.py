# -*- coding: utf-8 -*-
"""A/B TESTİ — sade vs detaylı görünüm, hangisi daha iyi anlaşılıyor?

Meta ::HATIRLAT57: iki görünüm var ama hangisinin daha iyi anlaşıldığı ölçülmedi.
Deterministik atama + append-only sonuç + kazanan analizi.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from pathlib import Path
from typing import Any

from ui import auth

AB_FILENAME = "ab_results.jsonl"
AB_PATH: Path | None = None
VARIANTS = ("sade", "detayli")


def _path() -> Path:
    return Path(AB_PATH) if AB_PATH is not None else Path(auth.USERS_DIR) / AB_FILENAME


def assign(user: Any) -> dict[str, Any]:
    """Deterministik, stabil varyant ataması (kullanıcı bazlı)."""
    h = hashlib.sha256(str(user or "anon").encode("utf-8")).hexdigest()
    variant = VARIANTS[int(h[:8], 16) % len(VARIANTS)]
    return {"ok": True, "user": str(user or "anon"), "variant": variant,
            "live_allowed": False}


def record(user: Any, variant: str, metric: Any) -> dict[str, Any]:
    v = str(variant)
    if v not in VARIANTS:
        return {"ok": False, "reason": "ab:variant_yok", "live_allowed": False}
    try:
        m = float(metric)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "ab:metrik_yok", "live_allowed": False}
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"id": uuid.uuid4().hex[:12], "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "ts": time.time(), "user": str(user or "anon"),
           "variant": v, "metric": m, "live_allowed": False}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "id": rec["id"], "live_allowed": False}


def read(limit: int = 500) -> list[dict[str, Any]]:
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


def results(records: Any = None) -> dict[str, Any]:
    recs = list(records if records is not None else read())
    groups: dict[str, list[float]] = {v: [] for v in VARIANTS}
    for r in recs:
        v = str(r.get("variant"))
        if v in groups:
            try:
                groups[v].append(float(r.get("metric", 0)))
            except (TypeError, ValueError):
                continue
    means = {}
    for v, vals in groups.items():
        means[v] = round(sum(vals) / len(vals), 4) if vals else None
    valid = {k: v for k, v in means.items() if v is not None}
    winner = max(valid, key=valid.get) if valid else None
    return {"ok": True, "means": means, "n": {v: len(x) for v, x in groups.items()},
            "winner": winner, "live_allowed": False}


def audit(records: Any = None) -> dict[str, Any]:
    r = results(records)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "winner": r["winner"], "means": r["means"],
            "reason": ("A/B sonucu arayüz iyileştirme içindir; "
                       "NO-GO kararını etkilemez"),
            "live_allowed": False}
