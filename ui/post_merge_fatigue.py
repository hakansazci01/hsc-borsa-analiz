# -*- coding: utf-8 -*-
"""BİRLEŞTİRME SONRASI KARAR YORGUNLUĞU — görünür satır sayısı düştü mü?

Meta ::HATIRLAT73: 72 satırdan 5 panele inince bilişsel yük düştü mü, sade
görünüm hâlâ gerekli mi? Yeni görünür kontrol yok, sadece ölçüm.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

from ui import decision_fatigue as df, post_merge_value as pmv

SIMPLE_CARDS = df.SIMPLE_CARDS


def measure() -> dict[str, Any]:
    before = 72
    after = int(pmv.measure()["after_controls"])
    load_before = df.load_score(before)
    load_after = df.load_score(after)
    load_simple = df.load_score(after, simple_view=True)
    return {"ok": True, "before": before, "after": after,
            "visible_saved": before - after,
            "level_before": load_before["level"], "level_after": load_after["level"],
            "simple_level": load_simple["level"],
            "simple_still_needed": load_after["level"] == "yüksek",
            "live_allowed": False}


def audit() -> dict[str, Any]:
    m = measure()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "visible_saved": m["visible_saved"],
            "level_after": m["level_after"],
            "simple_still_needed": m["simple_still_needed"],
            "reason": ("birleştirme yükü azalttı ama sade görünüm hâlâ önerilir; "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
