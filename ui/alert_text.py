# -*- coding: utf-8 -*-
"""::DEV112 — alarm metinlerini kullanıcıya sade Türkçe sunar.

Teknik alan adları (symbol/direction/triggered) yalnızca denetim kayıtlarında
ve CSV'de kalır; ekranda ve cihazlar arası bildirimde sade Türkçe kullanılır.
Gerçek emir YOK, NO-GO korunur.
"""
from __future__ import annotations

from typing import Any

DIRECTION_TR = {"above": "üstüne çıktı", "below": "altına indi"}
NAMES_TR = {
    "BTC_TRY": "Bitcoin", "ETH_TRY": "Ethereum", "XRP_TRY": "Ripple",
    "DOGE_TRY": "Dogecoin", "SOL_TRY": "Solana", "BNB_TRY": "BNB",
    "LTC_TRY": "Litecoin", "ADA_TRY": "Cardano",
}


def _num(value: Any) -> str:
    """Büyük fiyatları Türkçe, okunabilir biçimde gösterir (bilimsel gösterim yok)."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if number.is_integer():
        text = f"{int(number):,}"
    else:
        text = f"{number:,.4f}".rstrip("0").rstrip(".")
    return text.replace(",", "\u0001").replace(".", ",").replace("\u0001", ".")


def display_name(symbol: Any) -> str:
    sym = str(symbol or "").strip().upper()
    return NAMES_TR.get(sym, sym or "Varlık")


def direction_tr(direction: Any) -> str:
    return DIRECTION_TR.get(str(direction or "").strip().lower(), "eşiği geçti")


def message(alert: dict[str, Any]) -> str:
    """Tek seferlik salt haber bildirimi metni."""
    threshold = _num(alert.get("threshold", ""))
    extra = ""
    if alert.get("fired_price") is not None:
        extra = f" (gerçekleşen: {_num(alert['fired_price'])} ₺)"
    # ::DEV157 — hisse alarmları günlük kapanışa göre çalışır; şeffaf ol.
    symbol = str(alert.get("symbol") or "").upper()
    source_note = "" if symbol.endswith("_TRY") else " · günlük kapanış"
    return (f"{display_name(symbol)} fiyatı {threshold} ₺ "
            f"{direction_tr(alert.get('direction'))}{extra}{source_note} — "
            f"haber bildirimi, işlem yok.")


def table(alerts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ekran tablosu — teknik anahtarlar yerine Türkçe sütunlar."""
    return [{
        "Varlık": display_name(a.get("symbol")),
        "Koşul": direction_tr(a.get("direction")),
        "Eşik": a.get("threshold", ""),
        "Durum": "Gerçekleşti" if a.get("triggered") else "Bekliyor",
        "Gerçekleşen fiyat": a.get("fired_price", ""),  # ::DEV129
        "Tarih": a.get("fired_at") or a.get("created") or "",
    } for a in alerts]
