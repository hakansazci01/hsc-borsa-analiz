# -*- coding: utf-8 -*-
"""VERİ SAKLAMA — eski defterler ne kadar durur, ne zaman arşivlenir?

Meta ::HATIRLAT56: append-only defterler birikiyor; saklama politikası yoksa
disk dolar ve gizlilik riski artar. Otomatik SİLME YOK, arşiv önerisi var.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from ui import auth

# gün cinsinden saklama süreleri (denetim için makul üst sınırlar)
POLICY = {
    "decision_ledger.jsonl": 365,
    "session_mirror.jsonl": 180,
    "session_commands.json": 90,
    "user_actions.jsonl": 365,
    "feedback.jsonl": 180,
    "crash_reports.jsonl": 365,
    "paper_observations.jsonl": 180,
    "engagement.jsonl": 180,
    "user_journey.jsonl": 180,
}


def check_file(path: Any, max_days: int) -> dict[str, Any]:
    p = Path(path)
    if not p.exists():
        return {"ok": False, "reason": "saklama:dosya_yok", "live_allowed": False}
    age_days = (time.time() - p.stat().st_mtime) / 86400.0
    size_kb = p.stat().st_size / 1024.0
    return {"ok": True, "file": p.name, "age_days": round(age_days, 2),
            "size_kb": round(size_kb, 2), "max_days": max_days,
            "archive_due": age_days > float(max_days),
            "live_allowed": False}


def audit(user_dir: Any = None) -> dict[str, Any]:
    base = Path(user_dir) if user_dir is not None else Path(auth.USERS_DIR)
    rows = []
    for name, days in POLICY.items():
        r = check_file(base / name, days)
        if r["ok"]:
            rows.append(r)
    due = [r["file"] for r in rows if r["archive_due"]]
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "files_checked": len(rows), "archive_due": due,
            "total_size_kb": round(sum(r["size_kb"] for r in rows), 2),
            "reason": ("saklama politikası disk ve gizlilik riskini yönetir; "
                       "otomatik silme yok, arşiv önerilir, NO-GO korunur"),
            "live_allowed": False}
