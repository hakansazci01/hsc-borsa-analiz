# -*- coding: utf-8 -*-
"""REPLAY FINGERPRINT — hangi sürümle hangi kanıtın üretildiği.

Meta ::ONAY7 ile onaylandı. Kaynak: TradeJS pre-live checklist
("Historical replay of the exact deployment matches expected decisions").

Modül, dağıtımın deterministik parmak izini üretir ve append-only kaydeder.
Hiçbir emir göndermez; yalnızca denetim izi.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from ui import auth

ROOT = Path(__file__).resolve().parent.parent
CRITICAL = (
    "streamlit_app.py", "config.yaml",
    "ui/order_gate.py", "ui/mirror_sequence.py", "ui/advanced_market.py",
    "ui/meta_labeling_audit.py", "ui/data_integrity.py", "ui/reconciliation.py",
    "ui/kill_switch_test.py", "app_pages/kar_merkezi.py",
    # ::DEV172 — alarm karar yolu da replay kanıtının parçası olmalı.
    "ui/watch_alerts.py", "ui/alert_feed.py", "ui/alert_scheduler.py",
    "ui/alert_text.py", "ui/audit_log.py", "backend/app/main.py",
)
LEDGER = Path(auth.USERS_DIR) / "replay_fingerprints.jsonl"
LEDGER_PATH: Path | None = None


def _path() -> Path:
    return Path(LEDGER_PATH) if LEDGER_PATH is not None else LEDGER


def fingerprint() -> dict[str, Any]:
    parts = []
    for rel in CRITICAL:
        p = ROOT / rel
        if not p.exists():
            parts.append((rel, "YOK"))
            continue
        h = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
        parts.append((rel, h))
    raw = "|".join(f"{k}={v}" for k, v in sorted(parts))
    return {"ok": True, "sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
            "files": dict(parts), "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "live_allowed": False}


def record() -> dict[str, Any]:
    f = fingerprint()
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"id": f["sha256"][:12], "at": f["at"], "ts": time.time(),
           "sha256": f["sha256"], "files": f["files"], "live_allowed": False}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "id": rec["id"], "live_allowed": False}


def read(limit: int = 50) -> list[dict[str, Any]]:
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


def verify() -> dict[str, Any]:
    current = fingerprint()
    rows = read()
    if not rows:
        return {"ok": True, "matches": None, "reason": "kayıt yok",
                "live_allowed": False}
    last = rows[-1]
    return {"ok": True, "matches": last.get("sha256") == current["sha256"],
            "current": current["sha256"][:12],
            "recorded": str(last.get("sha256", ""))[:12],
            "live_allowed": False}


def audit() -> dict[str, Any]:
    f = fingerprint()
    v = verify()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "fingerprint": f["sha256"][:12], "matches": v["matches"],
            "reason": ("replay fingerprint kanıt-sürüm eşleşmesini izler; "
                       "GO kanıtı değildir, NO-GO korunur"),
            "live_allowed": False}
