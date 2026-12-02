# -*- coding: utf-8 -*-
"""KULLANICI KATILIMI — hangi kontrol incelendi, hangisi hiç açılmadı.

Meta ::HATIRLAT51: 59 kontrol birikince hangisinin kullanıldığı bilinmezse
bakım boşa gider. Append-only görüntüleme kaydı + katılım özeti.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import json
import time
import uuid
from collections import Counter
from pathlib import Path
from typing import Any

from ui import auth

ENGAGEMENT_FILENAME = "engagement.jsonl"
ENGAGEMENT_PATH: Path | None = None


def _path() -> Path:
    return Path(ENGAGEMENT_PATH) if ENGAGEMENT_PATH is not None else Path(auth.USERS_DIR) / ENGAGEMENT_FILENAME


def record_view(user: Any, control: str, section: str = "kar_merkezi") -> dict[str, Any]:
    ctrl = str(control or "").strip()
    if not ctrl:
        return {"ok": False, "reason": "katilim:veri_yok", "live_allowed": False}
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"id": uuid.uuid4().hex[:12], "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "ts": time.time(), "user": str(user or "anon"),
           "control": ctrl[:120], "section": str(section)[:80], "live_allowed": False}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "id": rec["id"], "live_allowed": False}


def read_views(limit: int = 500) -> list[dict[str, Any]]:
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


def summary(expected: Any = None) -> dict[str, Any]:
    rows = read_views()
    counts = Counter(str(r.get("control", "?")) for r in rows)
    top = [{"control": k, "views": v} for k, v in counts.most_common(10)]
    never = []
    if expected:
        never = [str(x) for x in expected if str(x) not in counts]
    return {"ok": True, "total_views": len(rows), "unique_controls": len(counts),
            "top": top, "never_viewed": never, "live_allowed": False}


def audit(expected: Any = None) -> dict[str, Any]:
    s = summary(expected)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "total_views": s["total_views"], "unique": s["unique_controls"],
            "never_viewed": len(s["never_viewed"]),
            "reason": ("katılım ölçümü bakım önceliğini belirler; "
                       "karar vermez, NO-GO korunur"),
            "live_allowed": False}
