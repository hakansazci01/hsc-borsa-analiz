"""İLK EMEKLİLİK SONRASI DEĞER — oran yükseldi mi, bakım düştü mü?

Meta ::HATIRLAT87: emeklilik vaadi tasarruf; ölçülmeden tamam sayılmaz.
Yeni görünür kontrol yok, sadece ölçüm.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

from ui import maintenance_cost as mc
from ui import post_merge_value as pmv
from ui import retirement_apply as ra
from ui import tco
from ui import value_measurement as vm


def measure() -> dict[str, Any]:
    archived = len(ra.read_archive())
    before = int(pmv.measure()["after_controls"])  # 53
    after = max(1, before - archived)
    value = float(vm.audit()["value_tl"])
    cost_before = float(tco.audit(before)["total_tl"])
    cost_after = float(tco.audit(after)["total_tl"])
    return {"ok": True, "archived": archived, "before": before, "after": after,
            "ratio_before": round(value / cost_before, 3) if cost_before else None,
            "ratio_after": round(value / cost_after, 3) if cost_after else None,
            "cost_saved_tl": round(cost_before - cost_after, 2),
            "maint_before_h": float(mc.audit(before)["hours"]),
            "maint_after_h": float(mc.audit(after)["hours"]),
            "live_allowed": False}


def audit() -> dict[str, Any]:
    m = measure()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "archived": m["archived"], "ratio_after": m["ratio_after"],
            "cost_saved_tl": m["cost_saved_tl"],
            "maint_after_h": m["maint_after_h"],
            "reason": ("emeklilik sonrası ölçüm tasarrufu doğrular; "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
