# -*- coding: utf-8 -*-
"""ERİŞİLEBİLİRLİK — renk körlüğü + ekran okuyucu uyumlu durum etiketleri.

Meta ::HATIRLAT35: sistem 🟢/🔴 kullanıyor; renk körü kullanıcı NO-GO'yu
okuyamazsa denetim eksik. Her durum METİN + İKON + ARIA etiketi taşır.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

STATES = {
    "online": {"text": "ÇEVRİMİÇİ", "icon": "●", "aria": "çevrimiçi, bağlantı sağlıklı"},
    "offline": {"text": "ÇEVRİMDIŞI", "icon": "○", "aria": "çevrimdışı, bağlantı yok"},
    "go": {"text": "GO ADAYI", "icon": "△", "aria": "koşullu onay, canlı işlem yok"},
    "no_go": {"text": "NO-GO", "icon": "■", "aria": "hayır, işlem açılmıyor"},
    "locked": {"text": "KİLİTLİ", "icon": "▣", "aria": "canlı işlem kilitli"},
}


def status(key: str) -> dict[str, Any]:
    """Renkten bağımsız durum: metin + ikon + aria."""
    s = STATES.get(str(key))
    if s is None:
        return {"ok": False, "reason": "erişilebilirlik:durum_yok", "live_allowed": False}
    return {"ok": True, "key": key, "text": s["text"], "icon": s["icon"],
            "aria": s["aria"],
            "label": f"{s['icon']} {s['text']}",
            "live_allowed": False}


def format_status(key: str) -> str:
    s = status(key)
    return s["label"] if s["ok"] else "BİLİNMİYOR"


def scan_color_only(text: str) -> dict[str, Any]:
    """Metinde yalnızca renk/emoji ile verilmiş durum var mı?"""
    if not isinstance(text, str):
        return {"ok": False, "reason": "tarama:veri_yok", "live_allowed": False}
    words = ("ÇEVRİMİÇİ", "ÇEVRİMDIŞI", "NO-GO", "GO", "KİLİTLİ", "AÇIK", "KAPALI")
    has_emoji = any(e in text for e in ("🟢", "🔴", "🟡"))
    has_word = any(w in text.upper() for w in words)
    return {"ok": True, "has_color_emoji": has_emoji, "has_text": has_word,
            "accessible": not has_emoji or has_word, "live_allowed": False}


def audit(samples: Any = None) -> dict[str, Any]:
    items = [scan_color_only(str(x)) for x in (samples or [
        "🟢 ÇEVRİMİÇİ", "🔴 ÇEVRİMDIŞI", "🔒 CANLI KAPALI — NO-GO",
    ])]
    inaccessible = sum(1 for x in items if x["ok"] and not x["accessible"])
    return {"ok": True, "go": False, "verdict": "NO-GO" if inaccessible == 0 else "İNCELENECEK",
            "samples": len(items), "inaccessible": inaccessible,
            "reason": ("durumlar renk yanında metinle de verilir; "
                       "erişilebilirlik kararı değiştirmez"),
            "live_allowed": False}
