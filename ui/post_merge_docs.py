# -*- coding: utf-8 -*-
"""BİRLEŞTİRME SONRASI DOKÜMANTASYON — tüm modüller kapsanıyor mu?

Meta ::HATIRLAT81: birleştirme dilde tuttu; dokümanda da tutmalı. Yeni görünür
kontrol yok, sadece ölçüm.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

from ui import docs_generator as dg


def measure() -> dict[str, Any]:
    a = dg.audit()
    idx = dg.module_index()
    readme = dg.readme()
    panels = ("Maliyet paneli", "Etiket sızıntısı paneli", "Emir uygulama paneli",
              "Risk paneli", "Operasyon paneli")
    panel_docs = sum(1 for p in panels if p.lower() in readme.lower())
    return {"ok": True, "modules": a["modules"],
            "undocumented": len(a["undocumented"]),
            "indexed": idx["count"],
            "panels_in_readme": panel_docs,
            "complete": not a["undocumented"] and panel_docs == len(panels),
            "live_allowed": False}


def audit() -> dict[str, Any]:
    m = measure()
    return {"ok": True, "go": False, "verdict": "NO-GO" if m["complete"] else "İNCELENECEK",
            "modules": m["modules"], "undocumented": m["undocumented"],
            "panels_in_readme": m["panels_in_readme"],
            "reason": ("dokümantasyon ölçümü bakım kolaylığını doğrular; "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
