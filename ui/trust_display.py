# -*- coding: utf-8 -*-
"""GÜVEN GÖSTERİMİ — gecikme etiketi, N/A, market durumu, bağlantı rozeti.

Meta ::UX1 + Google AI Mode ortak 1. öncelik: 0'ı fiyat sanmak ve kopukken
bağlı sanmak yanlış karar üretir. Bu modül salt okunur, emir YOK, NO-GO.
"""
from __future__ import annotations

import math
from typing import Any


def format_value(value: Any, suffix: str = "") -> str:
    """Eksik/NaN değeri ASLA 0 göstermez — 'N/A' döndürür."""
    if value is None:
        return "N/A"
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "N/A"
    if math.isnan(v) or math.isinf(v):
        return "N/A"
    return f"{v:,.2f}{suffix}"


def freshness_label(age_min: Any, *, expected_min: float = 15.0,
                    market_status: str = "") -> str:
    """Fiyatın yanında görünür tazelik etiketi."""
    if age_min is None:
        return "N/A · veri yok"
    try:
        age = max(0.0, float(age_min))
    except (TypeError, ValueError):
        return "N/A · veri yok"
    limit = float(expected_min)
    if age <= limit:
        label = f"TAZE · {age:.1f} dk önce"
    elif age <= limit * 1.5:
        label = f"GECİKMELİ · {age:.1f} dk"
    else:
        label = f"BAYAT · {age:.1f} dk — karar verilmez"
    status = str(market_status or "").strip()
    return f"{label}{' · ' + status if status else ''}"


def connection_badge(*, connected: bool, reconnecting: bool = False,
                     fallback_polling: bool = False) -> str:
    """WS bağlantı durumu — kopukken bağlı gösterilmez."""
    if reconnecting or not connected:
        base = "🔴 KOPTU — salt okunur"
    else:
        base = "🟢 BAĞLI"
    if fallback_polling:
        base += " · fallback polling"
    return base


def device_badge(device: str, *, controlling: str = "") -> str:
    """Her ekranda kalıcı kimlik + hedef cihaz (Meta ::DEV3)."""
    raw = str(device or "BİLİNMEYEN").strip().lower()
    dev = "MOBİL" if "mob" in raw else (
        "MASAÜSTÜ" if "masa" in raw or "desktop" in raw or "pc" == raw
        else str(device or "BİLİNMEYEN").strip().upper())
    icon = "📱" if dev == "MOBİL" else "🖥️"
    other = "MOBİL" if "MOB" not in dev else "MASAÜSTÜ"
    text = f"{icon} Bu cihaz: **{dev}** · karşı: {other}"
    if controlling:
        text += f" · 🎯 kontrol: {str(controlling).upper()}"
    return text


def audit() -> dict[str, Any]:
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "missing_value": "N/A", "live_allowed": False}
