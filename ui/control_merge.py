# -*- coding: utf-8 -*-
"""KONTROL BİRLEŞTİRME — örtüşen kontrolleri tespit et, sadeleştir.

Meta ::HATIRLAT44: 52 kontrol 60 sınırına yaklaşıyor; örtüşen kontroller
birleştirilip verify yükü azaltılmalı.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

OVERLAPS = (
    ("etiket_sizintisi", ("meta_labeling_audit", "purged_cv", "regime_transitions"),
     "aynı etiket çakışma/sızıntı sorununu farklı açılardan ölçüyor"),
    ("maliyet_modeli", ("cost_regime", "dynamic_slippage", "fee_sensitivity",
                        "liquidity_depth", "funding_cost"),
     "hepsi maliyet bileşenini farklı rejimde ölçüyor"),
    ("emir_uygulama", ("queue_fill_model", "execution_comparison", "adverse_selection"),
     "dolum olasılığı ve emir tipi aynı uygulama riskini kapsıyor"),
    ("risk_seri", ("stress_test", "var_cvar", "capital_preservation",
                   "grid_attribution"),
     "hepsi kayıp dağılımı ve sermaye yeterliliğine bakıyor"),
    ("gözlemsel_kapi", ("observed_signal_gate", "independent_audit", "model_risk"),
     "karar değiştirmeme kuralını farklı katmanlarda doğruluyor"),
    ("isletme", ("go_watchdog", "scheduled_verify", "auto_refresh", "backup_recovery",
                 "crash_report", "action_trace", "changelog"),
     "operasyonel izleme ve denetim izi tek başlıkta toplanabilir"),
)


def candidates() -> dict[str, Any]:
    groups = []
    for name, members, reason in OVERLAPS:
        if len(members) >= 2:
            groups.append({"merged_name": name, "members": list(members),
                           "count": len(members), "reason": reason,
                           "saves": len(members) - 1})
    total_saves = sum(g["saves"] for g in groups)
    return {"ok": True, "groups": groups, "n_groups": len(groups),
            "potential_savings": total_saves, "live_allowed": False}


def audit(current: int = 52) -> dict[str, Any]:
    c = candidates()
    projected = current - c["potential_savings"]
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "current": current, "projected": projected,
            "groups": c["n_groups"], "savings": c["potential_savings"],
            "reason": ("birleştirme verify yükünü azaltır ama kapsamı daraltabilir; "
                       "karar vermez, NO-GO korunur"),
            "live_allowed": False}
