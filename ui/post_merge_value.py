"""BİRLEŞTİRME SONRASI DEĞER ÖLÇÜMÜ — 0.91 → 1.25 öngörüsü doğrulandı mı?

Meta ::HATIRLAT71: 5/5 birleştirme sonrası oran ve bakım süresi yeniden ölçülür.
Bu bir ÖLÇÜM modülüdür, yeni görünür kontrol değildir.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

from ui import control_merge as cm
from ui import maintenance_cost as mc
from ui import tco
from ui import value_measurement as vm

BEFORE_CONTROLS = 72


def measure() -> dict[str, Any]:
    savings = cm.candidates()["potential_savings"]
    after = max(1, BEFORE_CONTROLS - savings)
    value = float(vm.audit()["value_tl"])
    cost_before = float(tco.audit(BEFORE_CONTROLS)["total_tl"])
    cost_after = float(tco.audit(after)["total_tl"])
    maint_before = float(mc.audit(BEFORE_CONTROLS)["hours"])
    maint_after = float(mc.audit(after)["hours"])
    return {"ok": True, "before_controls": BEFORE_CONTROLS, "after_controls": after,
            "saved_controls": savings,
            "ratio_before": round(value / cost_before, 3) if cost_before else None,
            "ratio_after": round(value / cost_after, 3) if cost_after else None,
            "cost_saved_tl": round(cost_before - cost_after, 2),
            "maint_before_h": maint_before, "maint_after_h": maint_after,
            "target_met": bool(value / cost_after > 1.0) if cost_after else False,
            "live_allowed": False}


def audit() -> dict[str, Any]:
    m = measure()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "before_controls": m["before_controls"],
            "after_controls": m["after_controls"],
            "ratio_before": m["ratio_before"], "ratio_after": m["ratio_after"],
            "target_met": m["target_met"], "saved_controls": m["saved_controls"],
            "reason": ("birleştirme sonrası ölçüm sürdürülebilirliği doğrular; "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
