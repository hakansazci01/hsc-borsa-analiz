# -*- coding: utf-8 -*-
"""DEĞER ÖLÇÜMÜ — 70 kontrolün kullanıcı değeri, maliyetle karşılaştırma.

Meta ::HATIRLAT62: TCO ₺96.600 ölçüldü ama değer ölçülmedi; değer maliyetten
azsa sistem sürdürülemez. Parametrik değer tahmini (kâr iddiası DEĞİL).

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

from ui import tco

# Değer kalemleri: kaçınılan risk / kazanılan denetim yeteneği (TL, parametrik)
VALUE_ITEMS = {
    "canlı_emir_riskinden_kacinis": 40000.0,
    "yanlis_karar_riski_azaltimi": 20000.0,
    "denetim_ve_izlenebilirlik": 15000.0,
    "mobil_pc_surekliligi": 8000.0,
    "bakim_ve_dogru zamani": 6000.0,
}


def estimate() -> dict[str, Any]:
    total = sum(VALUE_ITEMS.values())
    cost = tco.audit(70)
    cost_tl = float(cost.get("total_tl") or 0)
    net = total - cost_tl
    return {"ok": True, "value_tl": total, "cost_tl": cost_tl,
            "net_tl": round(net, 2), "ratio": round(total / cost_tl, 3) if cost_tl else None,
            "worth_it": net > 0, "items": VALUE_ITEMS,
            "note": "kaçınılan risk değeridir, kâr iddiası değildir",
            "live_allowed": False}


def audit() -> dict[str, Any]:
    e = estimate()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "value_tl": e["value_tl"], "cost_tl": e["cost_tl"],
            "ratio": e["ratio"], "worth_it": e["worth_it"],
            "reason": ("değer/cost oranı sürdürülebilirliği gösterir; "
                       "risk kaçınması kâr değildir, NO-GO korunur"),
            "live_allowed": False}
