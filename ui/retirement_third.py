# -*- coding: utf-8 -*-
"""ÜÇÜNCÜ EMEKLİLİK — azalan getiri kontrolü.

Meta ::HATIRLAT89: ilk iki aday +0.024 verdi; üçüncü de verirse devam, vermezse dur.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok, SİLME YOK.
"""

from __future__ import annotations

from typing import Any

from ui import post_retirement_value as prv, retirement_apply as ra, retirement_scan as rs, tco, value_measurement as vm

INDEX = 2  # üçüncü aday (0-tabanlı)


def evaluate_third() -> dict[str, Any]:
    archived = len(ra.read_archive())
    candidates = rs.scan()["candidates"]
    if len(candidates) <= INDEX:
        return {"ok": False, "reason": "üçüncü:aday_yok", "live_allowed": False}
    value = float(vm.audit()["value_tl"])
    before = 53 - archived
    cost_before = float(tco.audit(before)["total_tl"])
    cost_after = float(tco.audit(before - 1)["total_tl"])
    r0 = value / cost_before if cost_before else 0.0
    r1 = value / cost_after if cost_after else 0.0
    return {"ok": True, "candidate": candidates[INDEX]["control"],
            "ratio_before": round(r0, 4), "ratio_after": round(r1, 4),
            "gain": round(r1 - r0, 4), "worth_it": r1 > r0,
            "live_allowed": False}


def apply_third() -> dict[str, Any]:
    e = evaluate_third()
    if not e["ok"] or not e["worth_it"]:
        return {"ok": False, "reason": "üçüncü:azalan_getiri", "live_allowed": False}
    return ra.archive_candidate(rs.scan()["candidates"][INDEX])


def audit() -> dict[str, Any]:
    e = evaluate_third()
    if not e["ok"]:
        return {"ok": True, "go": False, "verdict": "NO-GO", "worth_it": False,
                "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "candidate": e["candidate"], "gain": e["gain"],
            "worth_it": e["worth_it"], "live_allowed": False}
