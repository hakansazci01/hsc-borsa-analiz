# -*- coding: utf-8 -*-
"""BİRLEŞTİRME SONRASI DİL — TR/EN terimler tutarlı mı, NO-GO sabit mi?

Meta ::HATIRLAT80: birleştirme yedeklemede tuttu; dilde de tutmalı.
Yeni görünür kontrol yok.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

from ui import localization_audit as la


def measure() -> dict[str, Any]:
    a = la.audit()
    no_go_tr = la.term("no_go", "tr")
    no_go_en = la.term("no_go", "en")
    stable = bool(no_go_tr["ok"] and no_go_en["ok"]
                  and no_go_tr["value"] == no_go_en["value"] == "NO-GO")
    return {"ok": True, "terms": a["terms"], "problems": len(a["problems"]),
            "no_go_stable": stable, "live_allowed": False}


def audit() -> dict[str, Any]:
    m = measure()
    return {"ok": True, "go": False, "verdict": "NO-GO" if m["no_go_stable"] else "İNCELENECEK",
            "terms": m["terms"], "problems": m["problems"],
            "no_go_stable": m["no_go_stable"],
            "reason": ("dil ölçümü anlaşılabilirliği doğrular; "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
