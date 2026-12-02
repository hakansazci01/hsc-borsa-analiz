# -*- coding: utf-8 -*-
"""OTURUM ZAMAN AŞIMI — oturum yaşı, eşik aşımı, otomatik çıkış durumu.

Meta ::ONAY17 ile onaylandı. ui/access_audit oturumları görünür kılar; bu modül
onlara 30 dk ömür ve "oturum sona erdi" durumu ekler.

HARD RULES: ŞİFRE/ANAHTAR/SECRET ASLA okunmaz veya loglanmaz. Gerçek emir/ağ
YOK, salt okunur (denetim defteri append-only), NO-GO korunur.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ui import auth, session_mirror as sm

SESSION_TIMEOUT_SEC = 1800.0  # 30 dakika
WARN_AT_SEC = SESSION_TIMEOUT_SEC * 0.8
LEDGER = Path(auth.USERS_DIR) / "session_timeout.jsonl"
LEDGER_PATH: Path | None = None
SESSION_EVENTS = ("session_start", "login")


def _path() -> Path:
    return Path(LEDGER_PATH) if LEDGER_PATH is not None else LEDGER


def _rows(path: Path, limit: int = 500) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    out: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out[-int(limit):]


def status(started_at: Any, *, now: Any = None,
           timeout_sec: float = SESSION_TIMEOUT_SEC) -> dict[str, Any]:
    """Tek oturumun durumunu hesapla (yaş / kalan / sona erdi mi)."""
    try:
        ts = float(started_at)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "oturum:veri_yok", "live_allowed": False}
    current = float(now) if now is not None else time.time()
    limit = float(timeout_sec)
    if ts <= 0 or limit <= 0:
        return {"ok": False, "reason": "oturum:gecersiz", "live_allowed": False}
    age = max(0.0, current - ts)
    expired = age >= limit
    return {"ok": True, "age_sec": round(age, 1), "timeout_sec": limit,
            "remaining_sec": round(max(0.0, limit - age), 1),
            "expired": expired, "warning": (not expired and age >= WARN_AT_SEC),
            "status": "OTURUM_SONA_ERDİ" if expired else "AKTİF",
            "live_allowed": False}


def observe(events: Any = None, *, now: Any = None) -> dict[str, Any]:
    """Olay akışından oturumları çıkar, en yeni başlangıçları değerlendir."""
    rows = list(events if events is not None else _rows(sm.EVENTS))
    starts: dict[str, float] = {}
    for r in rows:
        if r.get("action") not in SESSION_EVENTS:
            continue
        key = f"{str(r.get('user', '?'))}|{str(r.get('device', '?'))}"
        ts = float(r.get("ts", 0) or 0)
        if ts > starts.get(key, 0.0):
            starts[key] = ts
    states = {key: status(ts, now=now) for key, ts in starts.items()}
    expired = sum(1 for s in states.values() if s.get("expired") is True)
    warned = sum(1 for s in states.values() if s.get("warning") is True)
    return {"ok": True, "sessions": len(states), "expired": expired,
            "warning": warned, "states": states, "live_allowed": False}


def record(key: str, state: Any, *, actor: str = "sistem") -> dict[str, Any]:
    """Sona eren oturumu append-only deftere yazar (secret YOK)."""
    if not isinstance(state, dict) or state.get("expired") is not True:
        return {"ok": False, "reason": "oturum:sona_ermedi", "live_allowed": False}
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "ts": time.time(),
           "key": str(key)[:80], "age_sec": state.get("age_sec", 0),
           "timeout_sec": state.get("timeout_sec", SESSION_TIMEOUT_SEC),
           "status": "OTURUM_SONA_ERDİ", "actor": str(actor)[:60],
           "live_allowed": False}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "id": rec["at"], "live_allowed": False}


def audit() -> dict[str, Any]:
    o = observe()
    expired_log = _rows(_path())
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "sessions": o["sessions"], "expired": o["expired"],
            "warning": o["warning"], "logged_expirations": len(expired_log),
            "timeout_sec": SESSION_TIMEOUT_SEC,
            "reason": ("oturum zaman aşımı uyarı/iz üretir; şifre loglanmaz, "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
