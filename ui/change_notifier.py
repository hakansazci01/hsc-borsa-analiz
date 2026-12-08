"""DEĞİŞİM BİLDİRİMİ — Meta ::DEV16 + Gemini.

NO-GO neden dağılımı / skor eğilimi değiştiğinde uygulama İÇİ görünür uyarı.
Push YOK, OS bildirimi YOK, yazma/emir YOK. NO-GO korunur.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ui import auth
from ui import decision_audit as da
from ui import run_history as rh

LEDGER = Path(auth.USERS_DIR) / "change_notifications.jsonl"
LEDGER_PATH: Path | None = None


def _path() -> Path:
    return Path(LEDGER_PATH) if LEDGER_PATH is not None else LEDGER


def _rows() -> list[dict[str, Any]]:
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


def current() -> dict[str, Any]:
    dec = da.audit()
    hist = rh.series()
    top = dec.get("by_reason", {})
    return {"top_reason": max(top, key=top.get) if top else "yok",
            "records": dec.get("records", 0),
            "trend": str(hist.get("trend", "veri_yok"))}


def detect(*, now: float | None = None) -> dict[str, Any]:
    snap = current()
    rows = _rows()
    prior = rows[-1].get("state") if rows else None
    changes: list[str] = []
    if prior:
        if prior.get("top_reason") != snap["top_reason"]:
            changes.append(f"NO-GO nedeni değişti: {prior.get('top_reason')} → {snap['top_reason']}")
        if prior.get("trend") != snap["trend"]:
            changes.append(f"Skor eğilimi değişti: {prior.get('trend')} → {snap['trend']}")
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "ts": float(now if now is not None else time.time()),
           "state": snap, "changes": changes, "live_allowed": False}
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "changes": changes, "state": snap,
            "has_change": bool(changes)}


def recent(limit: int = 10) -> list[dict[str, Any]]:
    return list(reversed(_rows()))[:max(1, int(limit))]


def audit() -> dict[str, Any]:
    rows = _rows()
    changes = sum(1 for r in rows if r.get("changes"))
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "records": len(rows), "changes": changes,
            "live_allowed": False}
