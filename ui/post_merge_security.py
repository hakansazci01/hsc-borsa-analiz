# -*- coding: utf-8 -*-
"""BİRLEŞTİRME SONRASI GÜVENLİK — canlı bayraklar hâlâ kapalı mı?

Meta ::HATIRLAT77: birleştirme bakım/performansta tuttu; güvenlikte de
tutmalı. Yeni panelde güvensiz bayrak açılmadı mı? Yeni görünür kontrol yok.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

from ui import config_audit as ca, security_audit as sa


def measure() -> dict[str, Any]:
    cfg = ca.audit()
    sec = sa.audit()
    locked = bool(cfg["verdict"] == "NO-GO" and not cfg["unsafe"])
    clean = bool(sec["verdict"] == "NO-GO" and sec["hardcoded_secrets"] == 0)
    return {"ok": True, "flags_checked": cfg["flags_checked"],
            "unsafe": cfg["unsafe"], "locked": locked,
            "hardcoded_secrets": sec["hardcoded_secrets"],
            "leak_severity": sec["leak_severity"],
            "clean": clean, "secure": locked and clean,
            "live_allowed": False}


def audit() -> dict[str, Any]:
    m = measure()
    return {"ok": True, "go": False, "verdict": "NO-GO" if m["secure"] else "İNCELENECEK",
            "unsafe": m["unsafe"], "secrets": m["hardcoded_secrets"],
            "secure": m["secure"],
            "reason": ("birleştirme sonrası güvenlik doğrulaması; "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
