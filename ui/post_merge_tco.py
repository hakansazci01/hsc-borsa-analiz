"""BİRLEŞTİRME SONRASI TCO — ₺98.000 düştü mü, oran iyileşti mi?

Meta ::HATIRLAT84: birleştirme bakımda tuttu; toplam maliyette de tutmalı.
Yeni görünür kontrol yok, sadece ölçüm.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

from ui import post_merge_value as pmv
from ui import tco
from ui import value_measurement as vm


def measure() -> dict[str, Any]:
    after = int(pmv.measure()["after_controls"])
    before_cost = float(tco.audit(72)["total_tl"])
    after_cost = float(tco.audit(after)["total_tl"])
    value = float(vm.audit()["value_tl"])
    return {"ok": True, "before_controls": 72, "after_controls": after,
            "cost_before_tl": before_cost, "cost_after_tl": after_cost,
            "saved_tl": round(before_cost - after_cost, 2),
            "value_tl": value,
            "ratio_before": round(value / before_cost, 3) if before_cost else None,
            "ratio_after": round(value / after_cost, 3) if after_cost else None,
            "live_allowed": False}


def audit() -> dict[str, Any]:
    m = measure()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "cost_before_tl": m["cost_before_tl"],
            "cost_after_tl": m["cost_after_tl"], "saved_tl": m["saved_tl"],
            "ratio_after": m["ratio_after"],
            "reason": ("TCO ölçümü sürdürülebilirliği doğrular; "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
