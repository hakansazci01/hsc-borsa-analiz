"""N'İNCİ EMEKLİLİK — genel aday değerlendirme (azalan getiri kontrolü).

Meta ::HATIRLAT90: dördüncü ve sonraki adaylar için tek modül. Yeni görünür
kontrol yok; ölçüm + arşiv (silme yok).

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

from ui import retirement_apply as ra
from ui import retirement_scan as rs
from ui import tco
from ui import value_measurement as vm


def evaluate(n: int = 3) -> dict[str, Any]:
    """N'inci adayın (0-tabanlı) beklenen kazancını ölç."""
    archived = len(ra.read_archive())
    candidates = rs.scan()["candidates"]
    i = int(n)
    if i < 0 or i >= len(candidates):
        return {"ok": False, "reason": "ninci:aday_yok", "live_allowed": False}
    value = float(vm.audit()["value_tl"])
    before = 53 - archived
    cost_before = float(tco.audit(before)["total_tl"])
    cost_after = float(tco.audit(max(1, before - 1))["total_tl"])
    r0 = value / cost_before if cost_before else 0.0
    r1 = value / cost_after if cost_after else 0.0
    return {"ok": True, "index": i, "candidate": candidates[i]["control"],
            "gain": round(r1 - r0, 4), "worth_it": r1 > r0,
            "live_allowed": False}


def apply(n: int = 3) -> dict[str, Any]:
    e = evaluate(n)
    if not e["ok"] or not e["worth_it"]:
        return {"ok": False, "reason": "ninci:azalan_getiri", "live_allowed": False}
    return ra.archive_candidate(rs.scan()["candidates"][int(n)])


def audit(n: int = 3) -> dict[str, Any]:
    e = evaluate(n)
    if not e["ok"]:
        return {"ok": True, "go": False, "verdict": "NO-GO", "worth_it": False,
                "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "candidate": e["candidate"], "gain": e["gain"],
            "worth_it": e["worth_it"], "live_allowed": False}
