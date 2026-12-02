# -*- coding: utf-8 -*-
"""KULLANIM DIŞI BIRAKMA — bir kontrol ne zaman emekli olur, kriterler.

Meta ::HATIRLAT46: 54 kontrol sonsuza kadar büyüyemez; emekli kriteri yoksa
sistem şişer. Bu modül politika ve değerlendirme sağlar.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

CRITERIA = (
    "karar etkisi 30 günden fazla sıfır",
    "başka bir kontrolle tamamen örtüşüyor (birleştirildi)",
    "kanıt korelasyonu > %90 ve bağımsız bilgi yok",
    "bakım maliyeti > sağladığı denetim değeri",
    "veri kaynağı kaldırıldı / artık erişilemez",
)


def evaluate(control: str, stats: Any = None) -> dict[str, Any]:
    """Tek kontrolü emeklilik kriterlerine göre değerlendir."""
    s = stats if isinstance(stats, dict) else {}
    reasons = []
    if float(s.get("days_no_impact", 0) or 0) > 30:
        reasons.append(CRITERIA[0])
    if bool(s.get("fully_merged", False)):
        reasons.append(CRITERIA[1])
    if float(s.get("evidence_correlation", 0) or 0) > 0.90:
        reasons.append(CRITERIA[2])
    if float(s.get("maintenance_cost", 0) or 0) > float(s.get("audit_value", 1) or 1):
        reasons.append(CRITERIA[3])
    if bool(s.get("data_source_removed", False)):
        reasons.append(CRITERIA[4])
    eligible = bool(reasons)
    return {"ok": True, "control": str(control), "eligible": eligible,
            "reasons": reasons, "live_allowed": False}


def policy() -> dict[str, Any]:
    return {"ok": True, "criteria": list(CRITERIA),
            "default_action": "emekli edilen kontrol arşive taşınır, silinmez",
            "live_allowed": False}


def audit(candidates: Any = None) -> dict[str, Any]:
    p = policy()
    items = []
    for name, stats in (candidates or {}).items():
        r = evaluate(name, stats)
        if r["eligible"]:
            items.append(r)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "criteria": len(p["criteria"]), "eligible": len(items),
            "controls": items[:10],
            "reason": ("emeklilik politikası sadeleştirme içindir; "
                       "kontrol silinmez arşive taşınır, karar değişmez"),
            "live_allowed": False}
