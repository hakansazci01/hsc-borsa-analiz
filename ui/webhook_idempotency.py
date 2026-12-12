"""TRADINGVIEW WEBHOOK İDEMPOTENCY — P0.

Aynı alert'in (id veya içerik hash'i) iki kez işlenmesini engeller.
Bellek içi + dosya tabanlı dedup deposu. Emir göndermez.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, go=False sabit.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

_SEEN: dict[str, float] = {}


def _key(alert_id: str | None, payload: Any) -> str:
    if alert_id:
        return f"id:{alert_id}"
    raw = json.dumps(payload, sort_keys=True, default=str, ensure_ascii=False)
    return "hash:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def check(alert_id: str | None = None, payload: Any = None,
          *, ttl_sec: float = 3600.0) -> dict[str, Any]:
    """Alert daha önce işlendi mi? İşlenmediyse kaydet (idempotent)."""
    k = _key(alert_id, payload)
    now = time.time()
    # TTL temizliği
    expired = [kk for kk, ts in _SEEN.items() if now - ts > ttl_sec]
    for kk in expired:
        _SEEN.pop(kk, None)
    if k in _SEEN:
        return {"ok": True, "duplicate": True, "key": k,
                "first_seen_at": _SEEN[k], "live_allowed": False, "go": False}
    _SEEN[k] = now
    return {"ok": True, "duplicate": False, "key": k,
            "live_allowed": False, "go": False}


def reset() -> None:
    _SEEN.clear()


def size() -> int:
    return len(_SEEN)


def persist_path(path: str | Path | None = None) -> dict[str, Any]:
    """Dedup deposunu dosyaya yaz (opsiyonel kalıcılık)."""
    if path is None:
        return {"ok": False, "reason": "path_yok", "live_allowed": False}
    try:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(_SEEN, ensure_ascii=False), encoding="utf-8")
        return {"ok": True, "path": str(p), "count": len(_SEEN),
                "live_allowed": False, "go": False}
    except OSError as exc:
        return {"ok": False, "reason": str(exc), "live_allowed": False}


__all__ = ["check", "reset", "size", "persist_path"]
