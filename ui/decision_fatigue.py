# -*- coding: utf-8 -*-
"""KARAR YORGUNLUĞU — 50 kontrolün bilgi yükünü ölçer, sadeliği önerir.

Meta ::HATIRLAT42: 50 kontrol bilgi yükü yaratır; kullanıcı yorulursa NO-GO'yu
okumaz. Mobil sade görünüm zaten var; masaüstü için öneri üretir.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

MAX_COMFORTABLE = 8
SIMPLE_CARDS = 5


def load_score(controls: int, *, simple_view: bool = False) -> dict[str, Any]:
    """Görünen öğe sayısına göre bilişsel yük skoru."""
    n = int(controls)
    if n < 0:
        return {"ok": False, "reason": "yuk:veri_yok", "live_allowed": False}
    visible = SIMPLE_CARDS if simple_view else n
    score = min(100, int(visible * 100 / max(1, n))) if n else 0
    level = "düşük" if visible <= MAX_COMFORTABLE else "orta" if visible <= 20 else "yüksek"
    return {"ok": True, "controls": n, "visible": visible, "score": score,
            "level": level, "comfortable": visible <= MAX_COMFORTABLE,
            "live_allowed": False}


def recommend(controls: int, *, simple_view: bool = False) -> dict[str, Any]:
    if controls > MAX_COMFORTABLE and not simple_view:
        return {"ok": True, "use_simple": True,
                "reason": f"{controls} kontrol tek ekranda fazla — sade görünüm önerilir",
                "live_allowed": False}
    return {"ok": True, "use_simple": False, "reason": "yük kabul edilebilir",
            "live_allowed": False}


def audit(controls: int = 50, *, simple_view: bool = False) -> dict[str, Any]:
    s = load_score(controls, simple_view=simple_view)
    r = recommend(controls, simple_view=simple_view)
    if not s["ok"]:
        return {"ok": False, "reason": "audit:veri_yok", "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "level": s["level"], "visible": s["visible"],
            "use_simple": r["use_simple"],
            "reason": ("karar yorgunluğu arayüz sorunudur; sade görünüm NO-GO mesajını "
                       "korur, kararı değiştirmez"),
            "live_allowed": False}
