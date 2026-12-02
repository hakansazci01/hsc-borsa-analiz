# -*- coding: utf-8 -*-
"""EMEKLİLİK TABAN KURALI — min 40 kontrol + GO-kritik koruma.

Meta ::HATIRLAT93: TCO doğrusal olduğu için 'iyileşmezse dur' hiç tetiklenmez.
Taban: en az 40 etkin kontrol; edge/maliyet/risk/paper_only/canlı kilitleri
emekli edilemez; emeklilik gerçek değer kanıtıyla olur.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok, SİLME YOK.
"""

from __future__ import annotations

from typing import Any

from ui import retirement_apply as ra, retirement_nth as rn

MIN_CONTROLS = 40
GO_CRITICAL = (
    "hac", "pbo", "holm", "meta_labeling", "purged_cpcv",
    "cost_regime", "dynamic_slippage", "fee_sensitivity", "funding_cost",
    "var_cvar", "stress_test", "capital_preservation", "kelly",
    "paper_only", "live_lock", "config_audit", "observed_signal_gate",
    "go_watchdog", "edge", "maliyet", "risk",
)


def guard(candidate: Any) -> dict[str, Any]:
    """Tek aday için taban kuralı kontrolü."""
    name = str(candidate or "")
    archived = len(ra.read_archive())
    effective = 53 - archived
    if effective - 1 < MIN_CONTROLS:
        return {"ok": False, "reason": f"taban:en_az_{MIN_CONTROLS}_kontrol",
                "live_allowed": False}
    low = name.lower()
    if any(k in low for k in GO_CRITICAL):
        return {"ok": False, "reason": "taban:go_kritik_kontrol",
                "live_allowed": False}
    return {"ok": True, "candidate": name, "effective": effective,
            "next_effective": effective - 1, "live_allowed": False}


def apply_with_floor(n: int = 6) -> dict[str, Any]:
    e = rn.evaluate(n)
    if not e["ok"]:
        return {"ok": False, "reason": "taban:aday_yok", "live_allowed": False}
    g = guard(e["candidate"])
    if not g["ok"]:
        return g
    if not e["worth_it"]:
        return {"ok": False, "reason": "taban:azalan_getiri", "live_allowed": False}
    return ra.archive_candidate({"control": e["candidate"],
                                 "reasons": ["değer kanıtı: " + str(e["gain"])],
                                 "views": 0, "trust": None})


def audit() -> dict[str, Any]:
    archived = len(ra.read_archive())
    effective = 53 - archived
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "effective": effective, "min": MIN_CONTROLS,
            "floor_holds": effective >= MIN_CONTROLS,
            "go_critical_count": len(GO_CRITICAL),
            "reason": ("taban kuralı keyfi emekliliği engeller; "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
