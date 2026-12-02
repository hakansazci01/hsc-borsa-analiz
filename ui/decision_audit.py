# -*- coding: utf-8 -*-
"""KARAR DENETİM İZİ — Meta ::DEV10 + Gemini.

Her NO-GO kararı için: neden + maliyet SONRASI NET kanıt + replay fingerprint.
Append-only JSONL; secret YOK, emir YOK. GO kanıtı DEĞİLDİR, NO-GO korunur.

order_gate.py bu modülü import ETMEZ (döngüsel import yok); kayıt çağrısı
KÂR MERKEZİ / backend tarafından yapılır.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from ui import auth, order_gate, replay_fingerprint as rfp

LEDGER = Path(auth.USERS_DIR) / "decision_audit.jsonl"
LEDGER_PATH: Path | None = None
DEDUP_WINDOW_SEC = 60.0


def _path() -> Path:
    return Path(LEDGER_PATH) if LEDGER_PATH is not None else LEDGER


def _rows() -> list[dict[str, Any]]:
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
            out.append(obj)
    return out


def record(*, reason_code: str = "", net: Any = None, gross: Any = None,
           device: str = "masaustu", source: str = "kar_merkezi",
           note: str = "", now: float | None = None) -> dict[str, Any]:
    """Kararı append-only kaydeder. Aynı karar 60 sn içinde tekrar yazılmaz."""
    ts = float(now if now is not None else time.time())
    edge = order_gate.edge_status()
    reasons = [str(x) for x in (edge.get("reasons") or [])]
    code = str(reason_code or (reasons[0] if reasons else "edge_yok"))
    fp = rfp.fingerprint()
    raw = "|".join((code, str(net), str(gross), device,
                    str(fp.get("sha256", ""))[:12]))
    rec: dict[str, Any] = {
        "id": hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16],
        "at": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(ts)),
        "ts": ts, "device": str(device)[:40], "source": str(source)[:40],
        "status": "NO-GO", "reason_code": code[:240],
        "reasons": reasons[:8], "net": net, "gross": gross,
        "fingerprint": str(fp.get("sha256", ""))[:12],
        "note": str(note)[:200], "live_allowed": False,
    }
    rows = _rows()
    if rows:
        last = rows[-1]
        same = (last.get("reason_code") == rec["reason_code"]
                and last.get("net") == rec["net"]
                and last.get("fingerprint") == rec["fingerprint"])
        if same and abs(float(last.get("ts", 0)) - ts) <= DEDUP_WINDOW_SEC:
            return {"ok": True, "recorded": False, "reason": "tekrar",
                    "id": last.get("id"), "live_allowed": False}
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "recorded": True, "id": rec["id"],
            "live_allowed": False}


def recent(limit: int = 20) -> list[dict[str, Any]]:
    return list(reversed(_rows()))[:max(1, int(limit))]


def audit() -> dict[str, Any]:
    rows = _rows()
    counts: dict[str, int] = {}
    for r in rows:
        k = str(r.get("reason_code", "bilinmeyen"))
        counts[k] = counts.get(k, 0) + 1
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "records": len(rows), "by_reason": counts,
            "fingerprint": str(rfp.fingerprint().get("sha256", ""))[:12],
            "reason": "karar izi kanıttır; GO kanıtı değildir",
            "live_allowed": False}
