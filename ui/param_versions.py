# -*- coding: utf-8 -*-
"""STRATEJİ PARAMETRE SÜRÜMLERİ + ROLL-BACK — Meta ::DEV23 + Gemini.

Değişmez SHA256 snapshot'lar; her karar hangi parametre sürümüyle üretildi
izlenebilir. Roll-back YENİ bir sürüm kaydıdır (append-only, asla silmez).
KAĞIT ÜSTÜ: config.yaml'e yazmaz, canlı emir YOK, NO-GO korunur.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from ui import auth

LEDGER = Path(auth.USERS_DIR) / "param_versions.jsonl"
LEDGER_PATH: Path | None = None
# Yalnızca strateji parametreleri — secret/canlı anahtar ASLA.
WHITELIST = ("signal_weights", "risk", "strategy", "backtest", "indicators")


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


def digest(params: Any) -> str:
    raw = json.dumps(params, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def snapshot(params: dict[str, Any], *, note: str = "") -> dict[str, Any]:
    safe = {k: params[k] for k in WHITELIST if k in params}
    rows = _rows()
    rec = {"version": len(rows) + 1,
           "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "ts": time.time(),
           "sha256": digest(safe), "params": safe,
           "note": str(note)[:160], "rolled_back_from": None,
           "live_allowed": False}
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "version": rec["version"], "sha256": rec["sha256"],
            "live_allowed": False}


def current() -> dict[str, Any] | None:
    rows = _rows()
    return rows[-1] if rows else None


def versions(limit: int = 20) -> list[dict[str, Any]]:
    return list(reversed(_rows()))[:max(1, int(limit))]


def rollback(version: int, *, note: str = "") -> dict[str, Any]:
    """Hedef sürümün parametrelerini YENİ bir sürüm olarak kaydeder."""
    rows = _rows()
    target = next((r for r in rows if int(r.get("version", 0)) == int(version)), None)
    if target is None:
        return {"ok": False, "reason": "surum_yok", "live_allowed": False}
    return _append_restore(target.get("params") or {},
                           from_version=int(version), note=note)


def _append_restore(params: dict[str, Any], *, from_version: int,
                    note: str = "") -> dict[str, Any]:
    rows = _rows()
    rec = {"version": len(rows) + 1,
           "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "ts": time.time(),
           "sha256": digest(params), "params": params,
           "note": str(note)[:160], "rolled_back_from": int(from_version),
           "live_allowed": False}
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "version": rec["version"], "sha256": rec["sha256"],
            "rolled_back_from": int(from_version), "live_allowed": False}


def audit() -> dict[str, Any]:
    rows = _rows()
    cur = rows[-1] if rows else None
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "versions": len(rows),
            "current_sha256": str((cur or {}).get("sha256", ""))[:16],
            "live_allowed": False}
