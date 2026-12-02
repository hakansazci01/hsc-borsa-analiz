# -*- coding: utf-8 -*-
"""SALT OKUNUR DIŞA AKTARMA — Meta ::DEV18 + Gemini.

Karar izi + portföy geçmişini CSV/JSON olarak üretir. Sunucuda DOSYA YAZMAZ,
emir göndermez, secret içermez. Veri döndürür;NO-GO korunur.
"""
from __future__ import annotations

import csv
import io
import json
import os
from pathlib import Path
from typing import Any

from backend.app.core.decision_audit import recent as decision_rows
from backend.app.core.portfolio import snapshot as portfolio_snapshot

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DECISIONS = ROOT / "users" / "decision_audit.jsonl"
DEFAULT_PORTFOLIO = ROOT / "users" / "portfolio_runs.jsonl"

DECISION_FIELDS = ("id", "at", "device", "status", "reason_code",
                   "net", "gross", "fingerprint", "note")


def _read_jsonl(path: Path, limit: int) -> list[dict[str, Any]]:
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
    return out[-max(1, int(limit)):]


def _decisions(limit: int) -> list[dict[str, Any]]:
    for path in (Path(os.environ.get("HSC_DECISIONS_FILE") or DEFAULT_DECISIONS),):
        rows = _read_jsonl(path, limit)
        return [{k: r.get(k) for k in DECISION_FIELDS} for r in rows]
    return []


def _portfolio(limit: int) -> list[dict[str, Any]]:
    path = Path(os.environ.get("HSC_PORTFOLIO_FILE") or DEFAULT_PORTFOLIO)
    return _read_jsonl(path, limit)


def build(limit: int = 500) -> dict[str, Any]:
    decisions = _decisions(limit)
    portfolio = _portfolio(limit)
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "decisions": decisions, "portfolio": portfolio,
            "counts": {"decisions": len(decisions), "portfolio": len(portfolio)},
            "reason": ("salt okunur dışa aktarma; GO kanıtı değildir")}


def to_json(limit: int = 500) -> str:
    return json.dumps(build(limit), ensure_ascii=False, indent=2)


def to_csv(limit: int = 500) -> str:
    data = build(limit)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["section"] + list(DECISION_FIELDS))
    for r in data["decisions"]:
        writer.writerow(["decision"] + [r.get(k, "") for k in DECISION_FIELDS])
    pfields = ("symbol", "at", "net", "hodl_net", "gross", "note")
    writer.writerow([])
    writer.writerow(["section"] + list(pfields))
    for r in data["portfolio"]:
        writer.writerow(["portfolio"] + [r.get(k, "") for k in pfields])
    return buf.getvalue()
