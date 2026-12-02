# -*- coding: utf-8 -*-
"""KULLANICI EYLEM İZİ — hangi butona basıldı, hangi karar onaylandı.

Meta ::HATIRLAT26: karar defteri var ama kullanıcı eylemi yok; kimin neyi
onayladığı bilinmezse denetim eksik. Append-only eylem kaydı sağlar.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok. Gizli bilgi YOK.
"""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

from ui import auth

TRACE_FILENAME = "user_actions.jsonl"
TRACE_PATH: Path | None = None


def _path() -> Path:
    return Path(TRACE_PATH) if TRACE_PATH is not None else Path(auth.USERS_DIR) / TRACE_FILENAME


def record_action(user: Any, action: str, target: str = "", detail: Any = "") -> dict[str, Any]:
    """Tek kullanıcı eylemini append-only deftere yaz."""
    act = str(action or "").strip()
    if not act:
        return {"ok": False, "reason": "eylem:veri_yok", "live_allowed": False}
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"id": uuid.uuid4().hex[:12], "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "ts": time.time(), "user": str(user or "anon"), "action": act,
           "target": str(target)[:120],
           "detail": str(detail)[:200] if detail is not None else "",
           "order_placed": False, "live_allowed": False}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "id": rec["id"], "live_allowed": False}


def read_actions(user: Any = None, limit: int = 100) -> list[dict[str, Any]]:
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
        if isinstance(obj, dict) and (user is None or obj.get("user") == str(user)):
            out.append(obj)
    return out[-int(limit):]


def coverage(expected: Any, *, records: Any = None) -> dict[str, Any]:
    """Beklenen eylem tiplerinden hangileri kaydedilmiş?"""
    recs = list(records if records is not None else read_actions())
    seen = {r.get("action") for r in recs}
    missing = [str(x) for x in (expected or []) if str(x) not in seen]
    return {"ok": True, "expected": len(expected or []), "recorded": len(seen),
            "missing": missing, "complete": not missing, "live_allowed": False}


def audit(expected: Any = None, *, records: Any = None) -> dict[str, Any]:
    c = coverage(expected, records=records)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "complete": c["complete"], "missing": c["missing"],
            "reason": ("eylem izi denetim içindir; hiçbir eylem emir göndermez "
                       "veya canlı modu açmaz"),
            "live_allowed": False}
