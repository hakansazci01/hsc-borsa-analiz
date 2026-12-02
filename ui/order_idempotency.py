# -*- coding: utf-8 -*-
"""SİPARİŞ TEKİLLİĞİ — aynı istek iki kez gönderilemez (idempotency).

Meta ::ONAY10 ile onaylandı. Kaynak: QuantMatrix go-live checklist
("Client order id uniqueness verified", "Retries use idempotent logic").

Bu modül GERÇEK EMİR GÖNDERMEZ; yalnızca deterministik istek kimliği üretir
ve append-only kuyrukta tekrar gönderimi REDDEDER. paper_only / NO-GO.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from ui import auth

LEDGER = Path(auth.USERS_DIR) / "order_idempotency.jsonl"
LEDGER_PATH: Path | None = None


def _path() -> Path:
    return Path(LEDGER_PATH) if LEDGER_PATH is not None else LEDGER


def client_order_id(symbol: str, side: str, qty: Any, price: Any,
                    nonce: Any = "") -> str:
    """Deterministik, tekrar üretilebilir istek kimliği."""
    raw = f"{symbol}|{side}|{qty}|{price}|{nonce}"
    return "HSC-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def submit(request: Any, *, path: str | Path | None = None) -> dict[str, Any]:
    """Tek isteği kuyruğa kaydet; aynı id varsa RED (ikinci gönderim yok)."""
    if not isinstance(request, dict):
        return {"ok": False, "reason": "tekillik:veri_yok", "live_allowed": False}
    oid = str(request.get("id") or "")
    if not oid:
        return {"ok": False, "reason": "tekillik:id_yok", "live_allowed": False}
    p = Path(path) if path is not None else _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except (ValueError, TypeError):
                continue
            if isinstance(obj, dict):
                rows.append(obj)
    if any(str(r.get("id")) == oid for r in rows):
        return {"ok": True, "accepted": False, "duplicate": True,
                "reason": "tekillik:duplicate_id — aynı istek zaten kayıtlı",
                "live_allowed": False}
    rec = {"id": oid, "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "ts": time.time(), "symbol": str(request.get("symbol", "")),
           "side": str(request.get("side", "")), "order_placed": False,
           "paper_only": True, "live_allowed": False}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "accepted": True, "duplicate": False,
            "id": oid, "live_allowed": False}


def audit(*, path: str | Path | None = None) -> dict[str, Any]:
    p = Path(path) if path is not None else _path()
    rows = []
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except (ValueError, TypeError):
                continue
            if isinstance(obj, dict):
                rows.append(obj)
    ids = [str(r.get("id")) for r in rows if r.get("id")]
    duplicates = len(ids) - len(set(ids))
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "requests": len(rows), "duplicates": duplicates,
            "all_paper_only": all(r.get("order_placed") is False for r in rows),
            "reason": ("tekillik denetimi duplicate gönderimi engeller; "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
