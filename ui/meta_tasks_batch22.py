"""META 22. PARTİ — ipucu, ayarlar kartı, boş durum, log görüntüleyici, tam akış.

1) Her karta açıklayıcı ipucu + doğru görünüm kanıtı.
2) Ayarlar kartı + misafir modunda kaydetme engeli.
3) Tüm sayfalarda sade boş durum mesajları.
4) Tek tıkla log görüntüleyici.
5) Giriş → ipucu → ayarlar → loglar → izleme tam akış.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, misafir WRITE YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

CARD_TIPS = {
    "net_vs_hodl": "Grid neti ile BTC tut getirisini aynı dönemde karşılaştırır.",
    "izleme": "Saatlik fee/spread ölçümünü ve emir sayısını gösterir.",
    "haftalik": "Haftalık net, HODL ve sistem sağlığını özetler.",
    "fee": "Resmi ve BNB indirimli maliyet senaryolarını yan yana gösterir.",
    "disa_aktarma": "Raporu CSV olarak indirir, tek tıkla yedek alır.",
}
EMPTY_MESSAGES = ("veri yok", "henüz kayıt yok", "bekleniyor", "yok")


def card_tips(cards: Any) -> dict[str, Any]:
    if not isinstance(cards, (list, tuple)):
        return {"ok": False, "covered": 0, "reason": "tip:veri_yok",
                "live_allowed": False}
    missing = [c for c in cards if c not in CARD_TIPS]
    return {"ok": True, "cards": len(cards), "tips": CARD_TIPS,
            "missing": missing, "all_covered": not missing, "live_allowed": False}


def settings_card(guest_read_only: bool, save_attempted: bool = False) -> dict[str, Any]:
    blocked = bool(guest_read_only and save_attempted)
    return {"ok": True, "visible": True, "guest_read_only": bool(guest_read_only),
            "save_blocked": blocked, "message": "Misafir modu salt okunur",
            "live_allowed": False}


def empty_state_check(messages: Any) -> dict[str, Any]:
    if not isinstance(messages, (list, tuple)):
        return {"ok": False, "sade": False, "reason": "empty:veri_yok",
                "live_allowed": False}
    bad = []
    for m in messages:
        text = str(m).lower()
        if "traceback" in text or "exception" in text or len(text) > 120:
            bad.append(str(m)[:40])
    return {"ok": True, "count": len(messages), "bad": bad,
            "sade": not bad, "live_allowed": False}


def log_viewer(lines: Any) -> dict[str, Any]:
    if not isinstance(lines, (list, tuple)):
        return {"ok": False, "lines": 0, "reason": "log:veri_yok",
                "live_allowed": False}
    safe = [str(x).replace("\x00", "")[:200] for x in lines]
    return {"ok": True, "lines": len(safe), "preview": safe[:10],
            "live_allowed": False}


def full_flow(login: bool, tip: bool, settings: bool, logs: bool, monitoring: bool) -> dict[str, Any]:
    steps = {"giris": login, "ipucu": tip, "ayarlar": settings,
             "loglar": logs, "izleme": monitoring}
    return {"ok": True, "steps": steps, "all_ok": all(steps.values()),
            "live_opened": False, "live_allowed": False}
