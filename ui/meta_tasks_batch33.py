"""META 33. PARTİ — rapor açıklamaları, mobil, saatlik kilit, tam giriş.

1) Son denetim raporundaki 12 eklentinin açıklaması ana panelde + test.
2) Son mobil görsel testi (kartlar + grafikler sade).
3) Saatlik kilit testi (her saat canlı kapalı kalır).
4) Tam giriş testi (misafir + opsiyonel, tüm sayfalarda).
5) Tüm eklentiler + geri dön.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

ENTRIES = {
    "net_vs_hodl": "Grid neti vs HODL", "izleme": "Saatlik fee/spread",
    "gunluk_rapor": "Günlük net+HODL", "fee": "Resmi/BNB maliyet",
    "disa_aktarma": "CSV+yedek", "haftalik": "Haftalık özet",
    "ayarlar": "Ayarlar (misafir salt okunur)", "log": "Filtreli log",
    "saglik": "Sağlık rozeti", "misafir": "Salt okunur giriş",
    "arama": "Arama/filtre", "yedek": "Yedek niyeti",
}


def report_display(entries: Any) -> dict[str, Any]:
    if not isinstance(entries, dict) or not entries:
        return {"ok": False, "shown": 0, "reason": "rapor:veri_yok", "live_allowed": False}
    valid = [k for k in entries if str(entries[k]).strip()]
    return {"ok": True, "shown": len(valid), "all": len(valid) == len(ENTRIES),
            "live_allowed": False}


def final_mobile_visual(cards: Any, charts: Any) -> dict[str, Any]:
    if not isinstance(cards, (list, tuple)) or not isinstance(charts, (list, tuple)):
        return {"ok": False, "sade": False, "reason": "mobil:veri_yok", "live_allowed": False}
    return {"ok": True, "cards": len(cards), "charts": len(charts),
            "sade": bool(cards and charts), "live_allowed": False}


def hourly_lock(samples: Any) -> dict[str, Any]:
    if not isinstance(samples, (list, tuple)) or not samples:
        return {"ok": False, "locked": False, "reason": "kilit:veri_yok", "live_allowed": False}
    all_closed = all(bool(s) is False for s in samples)
    return {"ok": True, "hours": len(samples), "locked": all_closed,
            "live_allowed": False}


def full_login(pages: Any, guest: bool, optional: bool) -> dict[str, Any]:
    if not isinstance(pages, (list, tuple)) or not pages:
        return {"ok": False, "works": False, "reason": "giris:veri_yok", "live_allowed": False}
    works = bool((guest or optional) and len(pages) >= 27)
    return {"ok": True, "pages": len(pages), "guest": bool(guest),
            "optional": bool(optional), "works": works, "live_allowed": False}


def all_plugins(checks: Any) -> dict[str, Any]:
    if not isinstance(checks, dict) or not checks:
        return {"ok": False, "all_work": False, "reason": "plugin:veri_yok", "live_allowed": False}
    return {"ok": True, "checks": checks, "all_work": all(bool(v) for v in checks.values()),
            "return_to_meta": True, "live_opened": False, "live_allowed": False}
