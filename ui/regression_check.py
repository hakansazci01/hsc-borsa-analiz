# -*- coding: utf-8 -*-
"""SÜRÜM KARŞILAŞTIRMASI — eski vs yeni, gerileme var mı?

Meta ::HATIRLAT54: 62 kontrol birikince yeni sürüm eskisini bozabilir;
karşılaştırma olmadan gerileme fark edilmez.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

# yüksek değer = kötü
HIGHER_IS_WORSE = ("errors", "unsafe_flags", "crashes", "inaccessible")
# yüksek değer = iyi
HIGHER_IS_BETTER = ("tests_passed", "controls", "clean_checks")


def compare(old: Any, new: Any) -> dict[str, Any]:
    if not isinstance(old, dict) or not isinstance(new, dict):
        return {"ok": False, "reason": "karsilastirma:veri_yok", "live_allowed": False}
    changes = []
    for key in sorted(set(old) | set(new)):
        a, b = old.get(key), new.get(key)
        if a == b:
            continue
        kind = "nötr"
        try:
            av, bv = float(a), float(b)
            if key in HIGHER_IS_WORSE:
                kind = "gerileme" if bv > av else "iyileşme"
            elif key in HIGHER_IS_BETTER:
                kind = "gerileme" if bv < av else "iyileşme"
        except (TypeError, ValueError):
            kind = "değişim"
        changes.append({"metric": key, "old": a, "new": b, "kind": kind})
    regressions = [c for c in changes if c["kind"] == "gerileme"]
    return {"ok": True, "changes": changes, "regressions": regressions,
            "regressed": bool(regressions), "live_allowed": False}


def audit(old: Any, new: Any) -> dict[str, Any]:
    c = compare(old, new)
    if not c["ok"]:
        return {"ok": False, "reason": "regresyon_audit:veri_yok", "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "regressed": c["regressed"],
            "regression_count": len(c["regressions"]),
            "reason": ("gerileme tespiti sürüm kalitesini korur; "
                       "NO-GO zaten korunuyor, karar değiştirmez"),
            "live_allowed": False}
