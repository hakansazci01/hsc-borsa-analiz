# -*- coding: utf-8 -*-
"""Arşiv ve SHA256 zinciri salt-okunur durumu (Meta ::DEV40)."""
from __future__ import annotations

from typing import Any

from ui import log_rotation as lr


def snapshot() -> dict[str, Any]:
    p = lr.plan()
    v = lr.verify()
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "watched": p["watched"], "targets": p["targets"],
            "target_names": p["target_names"], "hash_chain_ok": v["ok"],
            "hash_verified": v["verified"], "hash_failed": v["failed"]}
