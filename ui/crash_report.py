# -*- coding: utf-8 -*-
"""ÇÖKME RAPORU — hangi kontrol çökertti, tekrar var mı?

Meta ::HATIRLAT36: hata yalıtımı var ama çökme izi yok; çökme tekrar ederse
nedeni bilinmez. Append-only çökme kaydı + tekrar sıralaması sağlar.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok. Gizli veri YOK.
"""

from __future__ import annotations

import json
import time
import uuid
from collections import Counter
from pathlib import Path
from typing import Any

from ui import auth

CRASH_FILENAME = "crash_reports.jsonl"
CRASH_PATH: Path | None = None


def _path() -> Path:
    return Path(CRASH_PATH) if CRASH_PATH is not None else Path(auth.USERS_DIR) / CRASH_FILENAME


def record_crash(control: str, error: Any, traceback: str = "") -> dict[str, Any]:
    """İzole edilmiş bir kontrol hatasını kaydet."""
    ctrl = str(control or "?").strip()[:120]
    if not ctrl or ctrl == "?":
        return {"ok": False, "reason": "cokme:veri_yok", "live_allowed": False}
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"id": uuid.uuid4().hex[:12], "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "ts": time.time(), "control": ctrl,
           "error": str(error)[:200] if error is not None else "",
           "traceback": str(traceback)[:600], "live_allowed": False}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "id": rec["id"], "live_allowed": False}


def read_crashes(limit: int = 100) -> list[dict[str, Any]]:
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


def recurrence(records: Any = None) -> dict[str, Any]:
    """Hangi kontrol tekrar tekrar çöküyor?"""
    recs = list(records if records is not None else read_crashes())
    c = Counter(str(r.get("control", "?")) for r in recs)
    ranked = sorted(c.items(), key=lambda x: x[1], reverse=True)
    return {"ok": True, "ranking": [{"control": k, "count": v} for k, v in ranked[:10]],
            "total": len(recs), "repeated": sum(1 for _, v in ranked if v > 1),
            "live_allowed": False}


def audit(records: Any = None) -> dict[str, Any]:
    r = recurrence(records)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "crashes": r["total"], "repeated": r["repeated"],
            "top": r["ranking"][0]["control"] if r["ranking"] else None,
            "reason": ("çökme izi tekrarı engellemeye yarar; "
                       "karar vermez, NO-GO korunur"),
            "live_allowed": False}
