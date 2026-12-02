# -*- coding: utf-8 -*-
"""ERİŞİM DENETİMİ — oturum geçmişi, başarısız giriş, şüpheli aktivite.

Meta ::ONAY15 ile onaylandı. Kaynak: oturum aynası olay akışı
(ui/session_mirror.py) ve kullanıcı eylem izi.

HARD RULES: ŞİFRE/ANAHTAR/SECRET ASLA okunmaz veya loglanmaz. Gerçek emir/ağ
YOK, salt okunur, NO-GO korunur.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ui import auth, session_mirror as sm

SESSION_EVENTS = ("session_start", "login", "logout", "navigate")


def _read_events(limit: int = 500) -> list[dict[str, Any]]:
    path = sm.EVENTS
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
        if isinstance(obj, dict) and obj.get("action") in SESSION_EVENTS:
            out.append(obj)
    return out[-int(limit):]


def summarize(events: Any = None) -> dict[str, Any]:
    rows = list(events if events is not None else _read_events())
    sessions = [r for r in rows if r.get("action") in ("session_start", "login")]
    devices: dict[str, int] = {}
    for r in sessions:
        d = str(r.get("device", "?"))
        devices[d] = devices.get(d, 0) + 1
    # 1 dakika içinde 5+ oturum başlatma = şüpheli
    now = time.time()
    recent = [r for r in sessions if float(r.get("ts", 0) or 0) >= now - 60]
    suspicious = len(recent) >= 5
    return {"ok": True, "events": len(rows), "sessions": len(sessions),
            "devices": devices, "recent_sessions": len(recent),
            "suspicious": suspicious, "live_allowed": False}


def audit() -> dict[str, Any]:
    s = summarize()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "sessions": s["sessions"], "devices": len(s["devices"]),
            "suspicious": s["suspicious"],
            "reason": ("erişim izi denetimi oturum görünürlüğü sağlar; "
                       "gizli değer loglanmaz, NO-GO korunur"),
            "live_allowed": False}
