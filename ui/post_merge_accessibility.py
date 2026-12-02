# -*- coding: utf-8 -*-
"""BİRLEŞTİRME SONRASI ERİŞİLEBİLİRLİK — renk+metin+aria korundu mu?

Meta ::HATIRLAT78: 5 panelde etiket korundu mu, 'yalnızca 🟢' hatası döndü mü?
Yeni görünür kontrol yok, sadece ölçüm.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ui import accessibility as ac

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "app_pages" / "kar_merkezi.py"


def measure() -> dict[str, Any]:
    try:
        text = PAGE.read_text(encoding="utf-8")
    except OSError:
        return {"ok": False, "reason": "erisilebilirlik:sayfa_yok", "live_allowed": False}
    scan = ac.scan_color_only(text)
    # 5 birleşik panel başlıkları metinli mi?
    panels = ("Maliyet paneli", "Etiket sızıntısı paneli", "Emir uygulama paneli",
              "Risk paneli", "Operasyon paneli")
    found = {p: p in text for p in panels}
    return {"ok": True, "panels": len(panels), "panels_with_text": sum(found.values()),
            "color_emoji_present": scan.get("has_color_emoji", False),
            "text_present": scan.get("has_text", False),
            "accessible": scan.get("accessible", False) and all(found.values()),
            "live_allowed": False}


def audit() -> dict[str, Any]:
    m = measure()
    if not m["ok"]:
        return {"ok": False, "reason": "audit:veri_yok", "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO" if m["accessible"] else "İNCELENECEK",
            "panels_with_text": m["panels_with_text"], "accessible": m["accessible"],
            "reason": ("erişilebilirlik ölçümü arayüz kalitesini doğrular; "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
