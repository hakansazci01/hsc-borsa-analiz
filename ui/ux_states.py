# -*- coding: utf-8 -*-
"""UX DURUMLARI — boş / yükleniyor / hata / yeniden dene.

Meta ::DEV8: ağ kopması veya veri yokken ekran donmasın; kullanıcıya ne olduğu
ve ne yapabileceği açıkça söylensin. Secret YOK, emir YOK, NO-GO korunur.
"""
from __future__ import annotations

from typing import Any

EMPTY_SUGGESTION = "Veri yok — PC açık mı? Aynı Wi-Fi'de misiniz? Yenileyin."
ERROR_SUGGESTION = "Bağlantı koptu — salt okunur. Yeniden bağlanmayı deneyin."


def empty_state(reason: str = "veri_yok") -> dict[str, Any]:
    return {"ok": True, "kind": "empty", "title": "VERİ-YOK",
            "detail": str(reason)[:200], "suggestion": EMPTY_SUGGESTION,
            "retry": True, "live_allowed": False}


def loading_state(label: str = "yükleniyor") -> dict[str, Any]:
    return {"ok": True, "kind": "loading", "title": "YÜKLENİYOR",
            "detail": str(label)[:200], "suggestion": "",
            "retry": False, "live_allowed": False}


def error_state(exc: Any, *, line: str = "") -> dict[str, Any]:
    name = type(exc).__name__ if isinstance(exc, BaseException) else str(exc or "hata")
    detail = str(exc)[:160] if isinstance(exc, BaseException) else ""
    return {"ok": True, "kind": "error", "title": f"HATA: {name}",
            "detail": f"{detail} · {line}"[:240], "suggestion": ERROR_SUGGESTION,
            "retry": True, "live_allowed": False}


def from_feed_status(status: Any, *, age_min: Any = None) -> dict[str, Any]:
    st = str(status or "").upper()
    if "YOK" in st or "BAYAT" in st or "KOPTU" in st:
        return empty_state(st)
    if "GECİKME" in st:
        return loading_state(f"{st} · {age_min} dk")
    return {"ok": True, "kind": "ok", "title": st or "TAZE",
            "detail": "", "suggestion": "", "retry": False,
            "live_allowed": False}


def audit() -> dict[str, Any]:
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "retry_supported": True, "live_allowed": False}
