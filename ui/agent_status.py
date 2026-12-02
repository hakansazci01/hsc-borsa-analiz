# -*- coding: utf-8 -*-
"""OPENCODE AKTİVİTE İBAREŞİ — kullanıcı ne yaptığımı canlı görebilsin.

Her eylem append-only kaydedilir; son kaydın yaşı "ÇALIŞIYOR / BEKLİYOR"
durumunu üretir. Secret YOK, canlı emir YOK, NO-GO korunur.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ACTIVITY = ROOT / ".ai_orchestrator" / "AKTIVITE.jsonl"
STALE_AFTER_SEC = 120.0
RUNNING = "ÇALIŞIYOR"
IDLE = "BEKLİYOR"


def log(action: str, detail: Any = "", *, status: str = "working") -> dict[str, Any]:
    ACTIVITY.parent.mkdir(parents=True, exist_ok=True)
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "ts": time.time(),
           "action": str(action)[:120], "detail": str(detail)[:300],
           "status": str(status)[:40], "live_allowed": False}
    with ACTIVITY.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def latest() -> dict[str, Any] | None:
    if not ACTIVITY.exists():
        return None
    last = None
    for line in ACTIVITY.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            last = obj
    return last


def status(now: Any = None) -> dict[str, Any]:
    r = latest()
    if r is None:
        return {"state": IDLE, "age_sec": None, "action": "kayıt yok",
                "at": "", "detail": "", "live_allowed": False}
    current = float(now) if now is not None else time.time()
    age = max(0.0, current - float(r.get("ts", 0) or 0))
    return {"state": RUNNING if age <= STALE_AFTER_SEC else IDLE,
            "age_sec": round(age, 1), "action": r.get("action", ""),
            "at": r.get("at", ""), "detail": r.get("detail", ""),
            "live_allowed": False}


def badge() -> str:
    s = status()
    icon = "🟢" if s["state"] == RUNNING else "⚪"
    return (f"{icon} OpenCode: **{s['state']}** · son eylem: {s['action']} "
            f"· {s['at']} ({s['age_sec']} sn önce)")


def audit() -> dict[str, Any]:
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "status": status(), "live_allowed": False}
