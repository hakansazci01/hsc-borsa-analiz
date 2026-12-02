# -*- coding: utf-8 -*-
"""İKİNCİ EMEKLİLİK — azalan getiri var mı?

Meta ::HATIRLAT88: ilk emeklilik 0.024 iyileştirdi; ikincisi de iyileştirirse
devam, iyileştirmezse dur. Kanıt korunur, SİLME YOK.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

from ui import post_retirement_value as prv, retirement_apply as ra, retirement_scan as rs, tco, value_measurement as vm


def evaluate_second() -> dict[str, Any]:
    """İkinci adayın etkisini uygulamadan ölç (simülasyon)."""
    archived = len(ra.read_archive())
    candidates = rs.scan()["candidates"]
    if len(candidates) < 2:
        return {"ok": False, "reason": "ikinci:aday_yok", "live_allowed": False}
    value = float(vm.audit()["value_tl"])
    before = 53 - archived
    cost_before = float(tco.audit(before)["total_tl"])
    cost_after = float(tco.audit(before - 1)["total_tl"])
    ratio_before = value / cost_before if cost_before else 0.0
    ratio_after = value / cost_after if cost_after else 0.0
    gain = ratio_after - ratio_before
    return {"ok": True, "candidate": candidates[1]["control"],
            "ratio_before": round(ratio_before, 4),
            "ratio_after": round(ratio_after, 4),
            "gain": round(gain, 4), "worth_it": gain > 0,
            "live_allowed": False}


def apply_second() -> dict[str, Any]:
    e = evaluate_second()
    if not e["ok"] or not e["worth_it"]:
        return {"ok": False, "reason": "ikinci:azalan_getiri", "live_allowed": False}
    candidates = rs.scan()["candidates"]
    return ra.archive_candidate(candidates[1])


def audit() -> dict[str, Any]:
    e = evaluate_second()
    if not e["ok"]:
        return {"ok": True, "go": False, "verdict": "NO-GO", "worth_it": False,
                "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "candidate": e["candidate"], "gain": e["gain"],
            "worth_it": e["worth_it"], "live_allowed": False}
