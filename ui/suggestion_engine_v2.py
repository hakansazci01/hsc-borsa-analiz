"""ÖNERİ MOTORU v2 — Meta ::DEV31 + Gemini.

Çoklu aralık + risk + regresyon kanıtlarını TEK öneride birleştirir.
Salt okunur; ASLA otomatik uygulanmaz; karar kullanıcıda. NO-GO korunur.
"""
from __future__ import annotations

from typing import Any

from ui import regression_alerts as rga
from ui import risk_metrics as rm
from ui import suggestion_engine as v1


def suggest() -> dict[str, Any]:
    base = v1.suggest()
    risk = rm.metrics()
    reg = rga.analyze()
    flags = [f for f in risk.get("risk_flags", []) if f]
    reg_codes = [a.get("code") for a in reg.get("alerts", [])]

    combined: dict[str, Any] = {
        "ok": True, "verdict": "NO-GO", "live_allowed": False,
        "applied_any": False, "v1_suggestions": base.get("suggestions", []),
        "risk_flags": flags, "regression_codes": reg_codes,
        "evidence": {"max_drawdown": risk.get("max_drawdown"),
                     "volatility": risk.get("volatility"),
                     "alerts": len(reg_codes)},
        "actions": [],
    }
    actions: list[dict[str, Any]] = []

    if flags and reg_codes:
        actions.append({
            "code": "risk_ve_regresyon_birlikte",
            "title": "Risk ve regresyon aynı anda kötüleşti — değişiklikleri durdur",
            "rationale": "Drawdown/volatilite ve regresyon alarmları aynı pencerede; "
                         "hangi parametrenin etkisini ayırt etmek zor.",
            "evidence": {"risk_flags": flags, "regression": reg_codes},
        })
    elif flags:
        actions.append({
            "code": "risk_azalt",
            "title": "Risk bayraklarını gözden geçir",
            "rationale": "Risk metrikleri eşikleri aştı; öneri yalnızca yönlendirir.",
            "evidence": {"risk_flags": flags},
        })
    elif reg_codes:
        actions.append({
            "code": "regresyon_incele",
            "title": "Regresyon kaynağını incele",
            "rationale": "Sürüm sonrası kötüleşme sinyali var; roll-back kararı kullanıcıda.",
            "evidence": {"regression": reg_codes},
        })

    actions.extend(base.get("suggestions", [])[:2])
    for a in actions:
        a["applied"] = False
        a["live_allowed"] = False
    combined["actions"] = actions[:4]
    return combined


def audit() -> dict[str, Any]:
    s = suggest()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "actions": len(s["actions"]), "applied_any": False,
            "live_allowed": False}
