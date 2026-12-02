# -*- coding: utf-8 -*-
"""Windows tema tercihi — Meta ::DEV56.

Açık/koyu/otomatik; kalıcı, fail-closed. NO-GO rozeti her temada yüksek
kontrast korunur — tema yalnızca görünümü değiştirir, karar/kilit YOK.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any

from ui import auth

ROOT = Path(__file__).resolve().parent.parent
MODES = ("açık", "koyu", "otomatik")
CONFIG = ROOT / ".streamlit" / "config.toml"


def _file() -> Path:
    return auth.USERS_DIR / "theme_mode"


def load() -> str:
    try:
        value = _file().read_text(encoding="utf-8").strip().lower()
        if value in MODES:
            return value
    except (OSError, ValueError):
        pass
    return "otomatik"  # fail-closed


def snapshot() -> dict[str, Any]:
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "mode": load(), "modes": list(MODES),
            "requires_restart": True,
            "reason": ("tema yalnızca görünümdür; NO-GO kilidi ve gerçek emir "
                       "kuralları değişmez")}


def save(mode: str) -> dict[str, Any]:
    value = str(mode or "").strip().lower()
    if value not in MODES:
        return {"ok": False, "reason": "tema_gecersiz", "verdict": "NO-GO",
                "live_allowed": False}
    p = _file()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(value, encoding="utf-8")
    # Streamlit tema yapılandırması atomik yazılır (otomatik = varsayılan açık).
    try:
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        base = "dark" if value == "koyu" else "light"
        fd, tmp = tempfile.mkstemp(prefix="config.", suffix=".tmp",
                                   dir=str(CONFIG.parent))
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write('[theme]\nbase = "' + base + '"\n')
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, CONFIG)
    except OSError:
        return {"ok": True, "reason": "kaydedildi_yapilandirma_yazilamadi",
                "verdict": "NO-GO", "live_allowed": False}
    return {"ok": True, "mode": value, "verdict": "NO-GO",
            "live_allowed": False, "requires_restart": True,
            "reason": "tema kalıcı kaydedildi; tam görünüm için yeniden açın"}
