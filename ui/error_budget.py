# -*- coding: utf-8 -*-
"""HATA BÜTÇESİ — kabul edilebilir hata oranı ve sistem durma kuralı.

Meta ::HATIRLAT53: hata yalıtımı var ama bütçe yok; bütçe aşılınca sistemin
durup durmayacağı bilinmiyor. Fail-closed bütçe denetimi.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

MAX_ERRORS_PER_WINDOW = 5
WINDOW_RUNS = 100


def check(errors: int, runs: int = WINDOW_RUNS,
          max_errors: int = MAX_ERRORS_PER_WINDOW) -> dict[str, Any]:
    e, r, m = int(errors), int(runs), int(max_errors)
    if e < 0 or r < 1 or m < 0:
        return {"ok": False, "reason": "butce:veri_yok", "live_allowed": False}
    rate = e / r
    remaining = max(0, m - e)
    exceeded = e > m
    return {"ok": True, "errors": e, "runs": r, "rate": round(rate, 6),
            "max_errors": m, "remaining": remaining, "exceeded": exceeded,
            "action": "DURAKLAT — denetim güvenilmez" if exceeded else "izlemeye devam",
            "live_allowed": False}


def audit(errors: int = 0, runs: int = WINDOW_RUNS) -> dict[str, Any]:
    c = check(errors, runs)
    if not c["ok"]:
        return {"ok": False, "reason": "butce_audit:veri_yok", "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "exceeded": c["exceeded"], "remaining": c["remaining"],
            "action": c["action"],
            "reason": ("hata bütçesi izleme güvenilirliğini korur; "
                       "sistem zaten NO-GO, karar değiştirmez"),
            "live_allowed": False}
