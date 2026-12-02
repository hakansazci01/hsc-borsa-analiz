# -*- coding: utf-8 -*-
"""GERİ BİLDİRİM DÖNGÜSÜ — hangi kontrol anlaşılmadı, izi var mı?

Meta ::HATIRLAT33: eğitim turu var ama geri bildirim yok; hangi kontrolün
kafa karıştırdığı bilinmezse tur iyileşmez. Append-only geri bildirim sağlar.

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

FEEDBACK_FILENAME = "feedback.jsonl"
FEEDBACK_PATH: Path | None = None


def _path() -> Path:
    return Path(FEEDBACK_PATH) if FEEDBACK_PATH is not None else Path(auth.USERS_DIR) / FEEDBACK_FILENAME


def submit(user: Any, control: str, rating: Any, comment: str = "") -> dict[str, Any]:
    """Geri bildirim kaydet (1=anlamadım, 5=net)."""
    ctrl = str(control or "").strip()
    try:
        r = int(rating)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "geri_bildirim:puan_yok", "live_allowed": False}
    if not ctrl or not (1 <= r <= 5):
        return {"ok": False, "reason": "geri_bildirim:veri_yok", "live_allowed": False}
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"id": uuid.uuid4().hex[:12], "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "ts": time.time(), "user": str(user or "anon"), "control": ctrl[:120],
           "rating": r, "comment": str(comment)[:300],
           "live_allowed": False}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "id": rec["id"], "live_allowed": False}


def read(limit: int = 100) -> list[dict[str, Any]]:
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


def confusion_ranking(records: Any = None) -> dict[str, Any]:
    """En çok kafa karıştıran kontroller (düşük puan ağırlıklı)."""
    recs = list(records if records is not None else read())
    counts = Counter()
    for r in recs:
        try:
            rating = int(r.get("rating", 5))
        except (TypeError, ValueError):
            rating = 5
        counts[str(r.get("control", "?"))] += (6 - rating)
    ranked = sorted(counts.items(), key=lambda x: x[1], reverse=True)
    return {"ok": True, "ranking": [{"control": k, "confusion": v} for k, v in ranked[:10]],
            "total": len(recs), "live_allowed": False}


def audit(records: Any = None) -> dict[str, Any]:
    r = confusion_ranking(records)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "feedback_count": r["total"],
            "top": r["ranking"][0]["control"] if r["ranking"] else None,
            "reason": ("geri bildirim turu iyileştirir; karar vermez, NO-GO korunur"),
            "live_allowed": False}
