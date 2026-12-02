# -*- coding: utf-8 -*-
"""Parametre sürümleri salt-okunur görünümü (Meta ::DEV23). NO-GO."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_FILE = ROOT / "users" / "param_versions.jsonl"
WHITELIST = ("signal_weights", "risk", "strategy", "backtest", "indicators")


def _path() -> Path:
    return Path(os.environ.get("HSC_PARAM_FILE") or DEFAULT_FILE)


def versions(limit: int = 20) -> list[dict[str, Any]]:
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
            out.append({k: obj.get(k) for k in
                        ("version", "at", "sha256", "note",
                         "rolled_back_from", "live_allowed")})
    return list(reversed(out))[:max(1, int(limit))]
