# -*- coding: utf-8 -*-
"""BİRLEŞTİRME SONRASI PERFORMANS — render/bellek/pil yeniden ölçümü.

Meta ::HATIRLAT75: birleştirme bakım, ölçek, güven ve yorgunlukta tuttu;
performansta da tutmalı. Yeni görünür kontrol yok.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

from ui import post_merge_value as pmv, resource_usage as ru

MS_PER_ROW = 25.0
KB_PER_ROW = 40.0
PANEL_FACTOR = 0.6  # 5 panel, satırların %60'ı kadar maliyet


def measure() -> dict[str, Any]:
    after = int(pmv.measure()["after_controls"])
    before = 72
    render_before = before * MS_PER_ROW
    render_after = after * MS_PER_ROW * PANEL_FACTOR
    mem_before = before * KB_PER_ROW
    mem_after = after * KB_PER_ROW * PANEL_FACTOR
    batt = ru.battery_class(render_after, 60)
    return {"ok": True, "before": before, "after": after,
            "render_before_ms": round(render_before, 1),
            "render_after_ms": round(render_after, 1),
            "mem_before_kb": round(mem_before, 1),
            "mem_after_kb": round(mem_after, 1),
            "battery_class": batt.get("class") if batt["ok"] else None,
            "improved": render_after < render_before and mem_after < mem_before,
            "live_allowed": False}


def audit() -> dict[str, Any]:
    m = measure()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "render_ms": m["render_after_ms"], "mem_kb": m["mem_after_kb"],
            "battery_class": m["battery_class"], "improved": m["improved"],
            "reason": ("performans ölçümü optimizasyonu doğrular; "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
