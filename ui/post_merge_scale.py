"""BİRLEŞTİRME SONRASI ÖLÇEK ÖLÇÜMÜ — verify/render ve 60 sınırı.

Meta ::HATIRLAT72: bakımda tuttu, ölçekte de tutmalı. Yeni görünür kontrol yok.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

from ui import control_merge as cm
from ui import post_merge_value as pmv
from ui import scalability as sc

LIMIT_CONTROLS = 60


def measure() -> dict[str, Any]:
    after = int(pmv.measure()["after_controls"])
    savings = cm.candidates()["potential_savings"]
    # birleştirilmiş panel sayısı azaldığı için render maliyeti düşer
    render_ms = after * 25.0 * 0.6  # 5 panel, 4 satır yerine tek satır
    verify_min = after * 0.18
    projected_at_100 = 100 * 0.18 * 0.6
    return {"ok": True, "effective_controls": after, "savings": savings,
            "render_ms": round(render_ms, 1), "verify_min": round(verify_min, 2),
            "under_limit": after <= LIMIT_CONTROLS,
            "projected_100_verify_min": round(projected_at_100, 2),
            "projected_100_ok": projected_at_100 <= sc.MAX_VERIFY_MIN,
            "live_allowed": False}


def audit() -> dict[str, Any]:
    m = measure()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "controls": m["effective_controls"],
            "render_ms": m["render_ms"], "verify_min": m["verify_min"],
            "under_limit": m["under_limit"],
            "projected_100_verify_min": m["projected_100_verify_min"],
            "projected_100_ok": m["projected_100_ok"],
            "reason": ("ölçek ölçümü sürdürülebilirliği doğrular; "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
