"""DEĞER İYİLEŞTİRME — düşük değerli kontrolü bul, maliyeti düşür.

Meta ::HATIRLAT63: değer ₺89k < maliyet ₺98k; iyileştirme olmadan büyüme
zarar verir. Mevcut sinyalleri (katılım, güven, birleştirme, emeklilik)
birleştirerek somut öneri üretir.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

from ui import control_merge as cm
from ui import deprecation as dep
from ui import tco
from ui import value_measurement as vm


def candidates() -> dict[str, Any]:
    """Düşük değer adayları: örtüşen gruplar + emeklilik kriterleri."""
    merge = cm.candidates()
    retired = dep.audit()
    rows = []
    for g in merge["groups"][:5]:
        rows.append({"type": "birleştirme", "name": g["merged_name"],
                     "members": g["members"], "saves": g["saves"],
                     "reason": g["reason"]})
    before = tco.audit(70)
    after = tco.audit(70 - merge["potential_savings"])
    saving_tl = float(before["total_tl"]) - float(after["total_tl"])
    return {"ok": True, "rows": rows, "potential_savings": merge["potential_savings"],
            "saving_tl": round(saving_tl, 2),
            "retirement_criteria": retired["criteria"],
            "live_allowed": False}


def projection() -> dict[str, Any]:
    c = candidates()
    v = vm.audit()
    new_cost = float(v["cost_tl"]) - float(c["saving_tl"])
    new_ratio = float(v["value_tl"]) / new_cost if new_cost else None
    return {"ok": True, "current_ratio": v["ratio"],
            "projected_ratio": round(new_ratio, 3) if new_ratio else None,
            "cost_saving_tl": c["saving_tl"],
            "profitable": bool(new_ratio and new_ratio > 1.0),
            "live_allowed": False}


def audit() -> dict[str, Any]:
    c = candidates()
    p = projection()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "candidates": len(c["rows"]), "saving_tl": c["saving_tl"],
            "projected_ratio": p["projected_ratio"],
            "profitable_after": p["profitable"],
            "reason": ("değer iyileştirme önerisidir; otomatik birleştirme/silme YOK, "
                       "NO-GO korunur"),
            "live_allowed": False}
