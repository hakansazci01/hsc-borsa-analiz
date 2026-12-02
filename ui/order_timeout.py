# -*- coding: utf-8 -*-
"""EMİR ZAMAN AŞIMI — askıda kalan istekleri tespit et, bayatları işaretle.

Meta ::ONAY11 ile onaylandı. Kaynak: QuantMatrix ("Emergency halt", stale
order handling), trade app "pending order timeout".

Bu modül GERÇEK EMİR İPTALİ YAPMAZ; yalnızca paper istek defterini okur,
bayatları denetim kaydına 'expired' olarak yazar. paper_only / NO-GO.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ui import auth, order_idempotency as oii

TIMEOUT_SEC = 30.0
AUDIT_FILE = Path(auth.USERS_DIR) / "order_timeout.jsonl"
AUDIT_PATH: Path | None = None


def _path() -> Path:
    return Path(AUDIT_PATH) if AUDIT_PATH is not None else AUDIT_FILE


def _rows(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out


def check(rows: Any = None, *, now: Any = None,
          timeout_sec: float = TIMEOUT_SEC) -> dict[str, Any]:
    """Aktif ve bayat istekleri ayır."""
    items = list(rows if rows is not None else _rows(oii.LEDGER))
    current = float(now) if now is not None else time.time()
    active, expired = [], []
    for r in items:
        ts = float(r.get("ts", 0) or 0)
        age = current - ts if ts else 0.0
        (expired if age > float(timeout_sec) else active).append(
            {"id": str(r.get("id", "")), "age_sec": round(age, 1)})
    return {"ok": True, "active": len(active), "expired": len(expired),
            "total": len(items), "timeout_sec": float(timeout_sec),
            "live_allowed": False}


def mark_stale(rows: Any = None, *, now: Any = None,
               timeout_sec: float = TIMEOUT_SEC) -> dict[str, Any]:
    """Bayat istekleri append-only denetim defterine 'expired' yazar."""
    items = list(rows if rows is not None else _rows(oii.LEDGER))
    current = float(now) if now is not None else time.time()
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    marked = 0
    with p.open("a", encoding="utf-8") as fh:
        for r in items:
            ts = float(r.get("ts", 0) or 0)
            if ts and (current - ts) > float(timeout_sec):
                fh.write(json.dumps({"id": str(r.get("id", "")),
                                     "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                     "status": "expired",
                                     "note": "bayat istek, gerçek emir gönderilmedi",
                                     "live_allowed": False}, ensure_ascii=False) + "\n")
                marked += 1
    return {"ok": True, "marked": marked, "live_allowed": False}


def audit(rows: Any = None) -> dict[str, Any]:
    c = check(rows)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "active": c["active"], "expired": c["expired"],
            "reason": ("zaman aşımı denetimi bayat isteği görünür kılar; "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
