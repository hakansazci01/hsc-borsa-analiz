"""BİRLEŞTİRME SONRASI HATA BÜTÇESİ — izole hata/çökme oranı düştü mü?

Meta ::HATIRLAT76: birleştirme bakım, ölçek, performansta tuttu; hata
bütçesinde de tutmalı. Yeni görünür kontrol yok.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

from ui import crash_report as cr
from ui import error_budget as eb
from ui import post_merge_value as pmv


def measure() -> dict[str, Any]:
    errors = len(cr.read_crashes())
    after = int(pmv.measure()["after_controls"])
    before = 72
    rate_before = errors / float(before) if before else 0.0
    rate_after = errors / float(after) if after else 0.0
    budget = eb.check(errors, 100)
    return {"ok": True, "errors": errors, "before": before, "after": after,
            "rate_before": round(rate_before, 6), "rate_after": round(rate_after, 6),
            "budget_remaining": budget.get("remaining") if budget["ok"] else None,
            "exceeded": budget.get("exceeded") if budget["ok"] else False,
            "improved": rate_after <= rate_before,  # hata aynıysa yoğunluk artar, iyileşme değil
            "live_allowed": False}


def audit() -> dict[str, Any]:
    m = measure()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "errors": m["errors"], "after": m["after"],
            "exceeded": m["exceeded"],
            "budget_remaining": m["budget_remaining"],
            "reason": ("hata bütçesi ölçümü izleme güvenilirliğini korur; "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
