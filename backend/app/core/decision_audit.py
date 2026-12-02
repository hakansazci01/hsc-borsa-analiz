# -*- coding: utf-8 -*-
"""Karar izi SALT OKUNUR görünümü — Meta ::DEV10.

Streamlit tarafında yazılan append-only ledger'ı Android/Windows Flutter
istemcilerine sunar. Yazma YOK, emir YOK, NO-GO korunur.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_FILE = ROOT / "users" / "decision_audit.jsonl"


def _path() -> Path:
    return Path(os.environ.get("HSC_DECISIONS_FILE") or DEFAULT_FILE)


def recent(limit: int = 20) -> list[dict[str, Any]]:
    p = _path()
    if not p.exists():
        return []
    out: list[dict[str, Any]] = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            out.append({k: obj.get(k) for k in
                        ("id", "at", "ts", "device", "status", "reason_code",
                         "net", "gross", "fingerprint", "note")})
    return list(reversed(out))[:max(1, int(limit))]


def snapshot(limit: int = 20) -> dict[str, Any]:
    rows = recent(limit)
    return {"ok": True, "decisions": rows, "count": len(rows),
            "verdict": "NO-GO", "live_allowed": False}
