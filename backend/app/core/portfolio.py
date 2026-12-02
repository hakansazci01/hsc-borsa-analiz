# -*- coding: utf-8 -*-
"""Portföy salt-okunur görünümü (Meta ::DEV17). NO-GO korunur."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_FILE = ROOT / "users" / "portfolio_runs.jsonl"


def _path() -> Path:
    return Path(os.environ.get("HSC_PORTFOLIO_FILE") or DEFAULT_FILE)


def _fin(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


def snapshot() -> dict[str, Any]:
    p = _path()
    latest: dict[str, dict[str, Any]] = {}
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except (ValueError, TypeError):
                continue
            if isinstance(obj, dict) and obj.get("symbol"):
                latest[str(obj["symbol"])] = obj
    items = []
    for sym, r in latest.items():
        net = _fin(r.get("net"))
        if net is None:
            continue
        items.append({"symbol": sym, "net": round(net, 4),
                      "hodl_net": _fin(r.get("hodl_net"))})
    if not items:
        return {"ok": False, "reason": "portfoy:veri_yok",
                "verdict": "NO-GO", "live_allowed": False}
    weight = 1.0 / len(items)
    net_total = round(sum(x["net"] for x in items) * weight, 4)
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "symbols": len(items), "net_total": net_total,
            "by_symbol": sorted(items, key=lambda x: -x["net"])}
