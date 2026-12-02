# -*- coding: utf-8 -*-
"""ÖLÇEKLENEBİLİRLİK — 51 → 100 kontrol projeksiyonu ve sınırlar.

Meta ::HATIRLAT43: kontrol sayısı artıyor; 100'de verify/bakım çökerse sistem
sürdürülemez. Doğrusal projeksiyon + sınır denetimi.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

MAX_RENDER_MS = 3000.0
MAX_VERIFY_MIN = 15.0
MAX_MODULES = 80


def project(current: int, target: int = 100, *, render_ms_per_control: float = 25.0,
            verify_min_per_control: float = 0.18) -> dict[str, Any]:
    cur, tgt = int(current), int(target)
    if cur < 1 or tgt < cur:
        return {"ok": False, "reason": "olcek:veri_yok", "live_allowed": False}
    render = tgt * float(render_ms_per_control)
    verify = tgt * float(verify_min_per_control)
    return {"ok": True, "current": cur, "target": tgt,
            "projected_render_ms": round(render, 1),
            "projected_verify_min": round(verify, 2),
            "projected_modules": tgt,
            "render_ok": render <= MAX_RENDER_MS,
            "verify_ok": verify <= MAX_VERIFY_MIN,
            "modules_ok": tgt <= MAX_MODULES,
            "live_allowed": False}


def audit(current: int = 51, target: int = 100) -> dict[str, Any]:
    p = project(current, target)
    if not p["ok"]:
        return {"ok": False, "reason": "olcek_audit:veri_yok", "live_allowed": False}
    sustainable = p["render_ok"] and p["verify_ok"] and p["modules_ok"]
    return {"ok": True, "go": False, "verdict": "NO-GO" if sustainable else "ÖLÇEK-RİSKİ",
            "target": target, "render_ms": p["projected_render_ms"],
            "verify_min": p["projected_verify_min"],
            "sustainable": sustainable,
            "reason": ("ölçek projeksiyonu sürdürülebilirliği gösterir; "
                       "karar vermez, NO-GO korunur"),
            "live_allowed": False}
