# -*- coding: utf-8 -*-
"""Veri tazeliği salt-okunur görünümü (Meta ::DEV27). NO-GO."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_FILE = ROOT / "users" / "feed_verified.json"
MAX_AGE_SEC = 300.0


def snapshot(max_age_sec: float = MAX_AGE_SEC) -> dict[str, Any]:
    p = DEFAULT_FILE
    born = None
    try:
        born = float(json.loads(p.read_text(encoding="utf-8")).get("verified_at", 0))
        if born <= 0:
            born = None
    except (ValueError, TypeError, OSError):
        born = None
    now = time.time()
    age = None if born is None else max(0.0, now - born)
    stale = age is None or age > float(max_age_sec)
    return {"ok": not stale, "verdict": "NO-GO", "live_allowed": False,
            "stale": stale, "age_sec": None if age is None else round(age, 2),
            "max_age_sec": float(max_age_sec),
            "evidence": "BAYAT" if stale else "TAZE"}


def check_timeframe(interval: str = "15m", age_sec: float | None = None) -> dict[str, Any]:
    from ui import data_freshness as fr
    return fr.check_timeframe(interval, age_sec)


def retry_policy() -> dict[str, Any]:
    from ui import data_freshness as fr
    return fr.retry_policy()
