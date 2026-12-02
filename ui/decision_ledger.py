# -*- coding: utf-8 -*-
"""KARAR DEFTERİ — her NO-GO kararının gerekçe/veri/iz kaydı (tek kaynak).

Meta ::HATIRLAT17: 28 kontrol birikince hangi kararın hangi kanıta dayandığı
kaybolur. Bu modül append-only karar izi tutar ve kapsama denetimi yapar.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

from ui import auth

LEDGER_FILENAME = "decision_ledger.jsonl"
LEDGER_PATH: Path | None = None


def _path() -> Path:
    return Path(LEDGER_PATH) if LEDGER_PATH is not None else Path(auth.USERS_DIR) / LEDGER_FILENAME


def record(decision: str, verdict: str, evidence: Any, rationale: str, *,
           inputs: Any = None, path: str | Path | None = None) -> dict[str, Any]:
    """Tek NO-GO kararını append-only deftere yaz."""
    if not str(decision or "").strip() or not str(verdict or "").strip():
        return {"ok": False, "reason": "defter:veri_yok", "live_allowed": False}
    p = Path(path) if path is not None else _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"id": uuid.uuid4().hex[:12], "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "ts": time.time(), "decision": str(decision), "verdict": str(verdict).upper(),
           "evidence": evidence if isinstance(evidence, (dict, list, str, int, float)) else str(evidence),
           "rationale": str(rationale)[:500],
           "inputs": inputs if isinstance(inputs, (dict, list, str, int, float)) else None,
           "paper_only": True, "live_allowed": False}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "id": rec["id"], "live_allowed": False}


def read_ledger(path: str | Path | None = None, limit: int = 200) -> list[dict[str, Any]]:
    p = Path(path) if path is not None else _path()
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


def trace(decision: str, *, records: Any = None) -> dict[str, Any]:
    """Belirli kararın tüm izlerini döndür."""
    recs = list(records if records is not None else read_ledger())
    hits = [r for r in recs if r.get("decision") == decision]
    if not hits:
        return {"ok": False, "reason": "iz:karar_yok", "live_allowed": False}
    return {"ok": True, "decision": decision, "entries": hits,
            "latest_verdict": hits[-1].get("verdict"), "live_allowed": False}


def coverage(expected: Any, *, records: Any = None) -> dict[str, Any]:
    """Beklenen her kontrol için defterde kanıtlı kayıt var mı?"""
    recs = list(records if records is not None else read_ledger())
    seen = {r.get("decision") for r in recs}
    missing = [str(x) for x in (expected or []) if str(x) not in seen]
    complete = not missing
    bad = [r for r in recs if r.get("verdict") not in ("NO-GO", "NO_GO")
           or not r.get("evidence") or not r.get("rationale")]
    return {"ok": True, "expected": len(expected or []), "recorded": len(seen),
            "missing": missing, "complete": complete,
            "malformed": len(bad), "live_allowed": False}


def audit(expected: Any, *, records: Any = None) -> dict[str, Any]:
    """Karar defteri kapsama denetimi — GO üretmez."""
    c = coverage(expected, records=records)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "expected": c["expected"], "recorded": c["recorded"],
            "complete": c["complete"], "missing": c["missing"],
            "malformed": c["malformed"],
            "reason": ("defter yalnızca iz kaydıdır; eksik kayıt kararı geçersiz kılmaz "
                       "ama GO kanıtı da üretmez"),
            "live_allowed": False}
