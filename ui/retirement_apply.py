# -*- coding: utf-8 -*-
"""İLK EMEKLİLİK UYGULAMASI — adayı arşive taşı, SİLME YOK.

Meta ::HATIRLAT86: tarama öneri verdi; uygulama olmadan tasarruf gerçekleşmez.
Kanıt korunur, kaynak dosyalar silinmez; yalnızca arşiv kaydı eklenir.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

from ui import auth, retirement_scan as rs

ARCHIVE = Path(auth.USERS_DIR) / "archive"
ARCHIVE_FILE = ARCHIVE / "retired_controls.jsonl"
ARCHIVE_PATH: Path | None = None


def _path() -> Path:
    return Path(ARCHIVE_PATH) if ARCHIVE_PATH is not None else ARCHIVE_FILE


def archive_candidate(candidate: Any) -> dict[str, Any]:
    """Tek adayı arşive yaz (kanıtı koru, kaynağı silme)."""
    if not isinstance(candidate, dict) or not candidate.get("control"):
        return {"ok": False, "reason": "emeklilik:aday_yok", "live_allowed": False}
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"id": uuid.uuid4().hex[:12], "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "ts": time.time(), "control": str(candidate.get("control")),
           "reasons": list(candidate.get("reasons", [])),
           "evidence": {k: candidate.get(k) for k in ("views", "trust")},
           "deleted": False, "live_allowed": False}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "id": rec["id"], "deleted": False, "live_allowed": False}


def apply_first(*, records: Any = None) -> dict[str, Any]:
    """Taramadaki ilk adayı arşive taşı."""
    items = list(records if records is not None else rs.scan()["candidates"])
    if not items:
        return {"ok": False, "reason": "emeklilik:aday_yok", "live_allowed": False}
    return archive_candidate(items[0])


def read_archive() -> list[dict[str, Any]]:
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
    return out


def audit() -> dict[str, Any]:
    rows = read_archive()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "archived": len(rows),
            "none_deleted": all(r.get("deleted") is False for r in rows),
            "reason": ("emeklilik arşivi kanıtı korur, kaynak silinmez; "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
