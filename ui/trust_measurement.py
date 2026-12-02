# -*- coding: utf-8 -*-
"""GÜVEN ÖLÇÜMÜ — kullanıcı 56 kontrolden hangisine güveniyor/güvenmiyor?

Meta ::HATIRLAT48: güven ölçülmeden hangi kontrole inanıldığı bilinmez.
Append-only güven kaydı + kontrol bazlı ortalama ve düşük güven sıralaması.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

from ui import auth

TRUST_FILENAME = "trust_scores.jsonl"
TRUST_PATH: Path | None = None


def _path() -> Path:
    return Path(TRUST_PATH) if TRUST_PATH is not None else Path(auth.USERS_DIR) / TRUST_FILENAME


def record(user: Any, control: str, score: Any) -> dict[str, Any]:
    """Kontrol bazlı güven puanı (1=hiç güvenmiyorum, 5=tam güven)."""
    ctrl = str(control or "").strip()
    try:
        s = int(score)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "guven:puan_yok", "live_allowed": False}
    if not ctrl or not (1 <= s <= 5):
        return {"ok": False, "reason": "guven:veri_yok", "live_allowed": False}
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"id": uuid.uuid4().hex[:12], "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "ts": time.time(), "user": str(user or "anon"),
           "control": ctrl[:120], "score": s, "live_allowed": False}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "id": rec["id"], "live_allowed": False}


def read(limit: int = 200) -> list[dict[str, Any]]:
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


def scores(records: Any = None) -> dict[str, Any]:
    """Kontrol bazlı ortalama güven ve en düşük sıralama."""
    recs = list(records if records is not None else read())
    groups: dict[str, list[int]] = {}
    for r in recs:
        try:
            groups.setdefault(str(r.get("control", "?")), []).append(int(r.get("score", 3)))
        except (TypeError, ValueError):
            continue
    table = []
    for control, vals in groups.items():
        avg = sum(vals) / len(vals)
        table.append({"control": control, "mean": round(avg, 3), "n": len(vals)})
    table.sort(key=lambda x: x["mean"])
    return {"ok": True, "table": table, "controls": len(table),
            "lowest": table[0] if table else None, "live_allowed": False}


def audit(records: Any = None) -> dict[str, Any]:
    s = scores(records)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "rated_controls": s["controls"],
            "lowest": s["lowest"]["control"] if s["lowest"] else None,
            "reason": ("güven ölçümü kullanılabilirliği iyileştirir; "
                       "karar vermez, NO-GO korunur"),
            "live_allowed": False}
