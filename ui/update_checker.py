# -*- coding: utf-8 -*-
"""OTOMATİK GÜNCELLEME KONTROLÜ — APK/EXE sürüm takibi ve uyarı.

Meta ::HATIRLAT34: paket elle dağıtılıyor; eski sürümde kalan kullanıcı eski
NO-GO kanıtıyla kalır. Yerel sürüm defteri + güncelleme gerekmesi uyarısı.

NOT: Otomatik indirme/yükleme YOK (güvenli); yalnızca sürüm farkını bildirir.
HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ui import auth

VERSION_FILE = "app_version.json"
CURRENT_VERSION = "1.0.0"


def _path() -> Path:
    return Path(auth.USERS_DIR) / VERSION_FILE


def _tuple(v: str) -> tuple[int, ...]:
    try:
        return tuple(int(x) for x in str(v).split("."))
    except (ValueError, AttributeError):
        return (0,)


def record_install(version: str = CURRENT_VERSION, platform: str = "pc") -> dict[str, Any]:
    """Kurulu sürümü yerel deftere yaz."""
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"version": str(version), "platform": str(platform),
           "installed_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "ts": time.time(), "live_allowed": False}
    p.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "record": rec, "live_allowed": False}


def installed_version() -> dict[str, Any]:
    p = _path()
    if not p.exists():
        return {"ok": False, "reason": "surum:kayit_yok", "live_allowed": False}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"ok": False, "reason": "surum:bozuk", "live_allowed": False}
    return {"ok": True, "version": str(data.get("version", "0")),
            "platform": str(data.get("platform", "?")),
            "installed_at": data.get("installed_at", ""), "live_allowed": False}


def check_update() -> dict[str, Any]:
    cur = installed_version()
    expected = CURRENT_VERSION
    if not cur["ok"]:
        return {"ok": True, "needs_update": True, "reason": "sürüm kaydı yok",
                "installed": None, "expected": expected, "live_allowed": False}
    needs = _tuple(cur["version"]) < _tuple(expected)
    return {"ok": True, "needs_update": needs, "installed": cur["version"],
            "expected": expected, "live_allowed": False}


def audit() -> dict[str, Any]:
    c = check_update()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "needs_update": c["needs_update"], "installed": c["installed"],
            "expected": c["expected"],
            "reason": ("sürüm uyarısı kanıt tazeliği içindir; "
                       "otomatik indirme/yükleme yapılmaz, NO-GO korunur"),
            "live_allowed": False}
