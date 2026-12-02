"""META 27. PARTİ — misafir/arama/yedek açıklamaları + mobil görsel.

1) Misafir butonu açıklaması + giriş çalışıyor kanıtı.
2) Arama eklentisi açıklaması + arama çalışıyor.
3) Yedek butonu açıklaması + niyet kaydı kanıtı.
4) Tüm kartlar mobilde sade.
5) Tüm eklentiler + geri dön.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, misafir WRITE YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

DESCRIPTIONS = {
    "misafir": "Şifresiz, salt okunur giriş sağlar; ayar yazılamaz, emir yok.",
    "arama": "Sembol/eşleşme arar ve filtreler, sadece okunur veri döner.",
    "yedek": "Yedek alma niyetini kaydeder; gerçek dosya yazımı ayrı katmanda.",
}
MOBILE_MAX_FIELDS = 3


def plugin_desc(name: str, data: Any) -> dict[str, Any]:
    desc = DESCRIPTIONS.get(name)
    if desc is None or data is None:
        return {"ok": False, "works": False, "reason": "aciklama:veri_yok",
                "live_allowed": False}
    empty = (isinstance(data, dict) and not data) or (isinstance(data, (list, tuple)) and not data)
    return {"ok": True, "name": name, "description": desc, "works": not empty,
            "live_allowed": False}


def guest_login_works(guest_flag: bool, read_only: bool) -> dict[str, Any]:
    ok = bool(guest_flag and read_only)
    return {"ok": True, "works": ok, "description": DESCRIPTIONS["misafir"],
            "orders": 0, "live_allowed": False}


def search_works(query: str, items: Any) -> dict[str, Any]:
    if not isinstance(items, (list, tuple)):
        return {"ok": False, "works": False, "reason": "arama:veri_yok",
                "live_allowed": False}
    q = str(query or "").strip().lower()
    hits = [x for x in items if not q or q in str(x).lower()]
    return {"ok": True, "works": bool(hits), "count": len(hits),
            "description": DESCRIPTIONS["arama"], "live_allowed": False}


def backup_intent(recorded: bool) -> dict[str, Any]:
    return {"ok": True, "description": DESCRIPTIONS["yedek"],
            "intent_recorded": bool(recorded), "file_written": False,
            "live_allowed": False}


def mobile_cards_sade(cards: Any) -> dict[str, Any]:
    if not isinstance(cards, (dict, list, tuple)):
        return {"ok": False, "sade": False, "reason": "mobil:veri_yok",
                "live_allowed": False}
    n = len(cards)
    return {"ok": True, "cards": n, "sade": bool(n <= MOBILE_MAX_FIELDS),
            "live_allowed": False}


def all_plugins(checks: Any) -> dict[str, Any]:
    if not isinstance(checks, dict) or not checks:
        return {"ok": False, "all_work": False, "reason": "plugin:veri_yok",
                "live_allowed": False}
    return {"ok": True, "checks": checks, "all_work": all(bool(v) for v in checks.values()),
            "return_to_meta": True, "live_opened": False, "live_allowed": False}
