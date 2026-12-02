# -*- coding: utf-8 -*-
"""KAPSAMLI PERFORMANS PROFİLİ — Meta ::DEV25 + Gemini.

Render/verify bütçeleri + WS p95 tek panel. Salt okunur, emir YOK,
NO-GO korunur. GO kanıtı DEĞİLDİR.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_FILE = ROOT / "users" / "performance_budget.jsonl"
RENDER_BUDGET = 5.0
VERIFY_BUDGET = 300.0
WS_BUDGET_MS = 500.0


def _rows() -> list[dict[str, Any]]:
    p = Path(os.environ.get("HSC_PERF_FILE") or DEFAULT_FILE)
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


def _kind(rows: list[dict[str, Any]], kind: str, budget: float) -> dict[str, Any]:
    vals = [float(r["seconds"]) for r in rows
            if r.get("kind") == kind and isinstance(r.get("seconds"), (int, float))
            and math.isfinite(float(r["seconds"]))]
    if not vals:
        return {"kind": kind, "samples": 0, "last": None,
                "over": False, "budget": budget}
    return {"kind": kind, "samples": len(vals), "last": round(vals[-1], 3),
            "over": vals[-1] > budget, "budget": budget}


def aggregate(latency: dict[str, Any] | None = None) -> dict[str, Any]:
    rows = _rows()
    p95 = (latency or {}).get("p95_ms")
    ws_over = isinstance(p95, (int, float)) and float(p95) > WS_BUDGET_MS
    render = _kind(rows, "render", RENDER_BUDGET)
    verify = _kind(rows, "verify", VERIFY_BUDGET)
    breach_count = sum(1 for r in rows if r.get("over") is True)
    flags = []
    if render["over"]:
        flags.append("render_asimi")
    if verify["over"]:
        flags.append("verify_asimi")
    if ws_over:
        flags.append("ws_p95_asimi")
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "render": render, "verify": verify,
            "ws": {"p95_ms": p95, "budget_ms": WS_BUDGET_MS, "over": ws_over},
            "breaches": breach_count, "flags": flags,
            "reason": "performans bütçeleri uyarıdır, GO kanıtı değildir"}
