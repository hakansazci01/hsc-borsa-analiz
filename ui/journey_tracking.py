# -*- coding: utf-8 -*-
"""KULLANICI YOLCULUĞU — hangi adımda takılıyor, huni analizi.

Meta ::HATIRLAT55: eğitim turu var ama yolculuk ölçülmedi; kullanıcı nerede
takılıyor bilinmezse tur iyileşmez. Append-only adım kaydı + huni.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

from ui import auth

JOURNEY_FILENAME = "user_journey.jsonl"
JOURNEY_PATH: Path | None = None
STEPS = ("giris", "ana_panel", "kar_merkezi", "egitim_turu", "cihaz_aynasi", "paper_raporu")


def _path() -> Path:
    return Path(JOURNEY_PATH) if JOURNEY_PATH is not None else Path(auth.USERS_DIR) / JOURNEY_FILENAME


def record_step(user: Any, step: str) -> dict[str, Any]:
    s = str(step or "").strip()
    if not s:
        return {"ok": False, "reason": "yolculuk:veri_yok", "live_allowed": False}
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"id": uuid.uuid4().hex[:12], "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "ts": time.time(), "user": str(user or "anon"), "step": s[:80],
           "live_allowed": False}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "id": rec["id"], "live_allowed": False}


def read_steps(limit: int = 500) -> list[dict[str, Any]]:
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


def funnel(records: Any = None) -> dict[str, Any]:
    recs = list(records if records is not None else read_steps())
    counts = {}
    for r in recs:
        s = str(r.get("step", "?"))
        counts[s] = counts.get(s, 0) + 1
    rows = []
    prev = None
    for s in STEPS:
        n = counts.get(s, 0)
        drop = None if prev is None or prev == 0 else max(0.0, 1.0 - n / prev)
        rows.append({"step": s, "visits": n, "dropoff": None if drop is None else round(drop, 3)})
        prev = n
    stuck = max(rows, key=lambda r: (r["dropoff"] if r["dropoff"] is not None else -1))
    return {"ok": True, "rows": rows, "total_steps": len(recs),
            "worst_dropoff_step": stuck["step"], "live_allowed": False}


def audit(records: Any = None) -> dict[str, Any]:
    f = funnel(records)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "total_steps": f["total_steps"],
            "worst_step": f["worst_dropoff_step"],
            "reason": ("yolculuk analizi eğitim turunu iyileştirir; "
                       "karar vermez, NO-GO korunur"),
            "live_allowed": False}
