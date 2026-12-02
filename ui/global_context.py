"""
Küresel bağlam — SALT OKUNUR dünya gözlemi katmanı.

Bu modül emir kaynağı DEĞİLDİR; yalnızca bağlam içindir.

Amaç: "Dünyayı izle, Türkiye'de tek yerden, tek kuralla işlem yap."
Bu katman dünyayı İZLER (makro takvim + küresel piyasa göstergeleri);
emir ÜRETMEZ, emir GÖNDERMEZ, borsa/broker emir API'sine bağlanmaz.
Türkiye'deki işlemler tek kurala (Binance TR) aittir; bu modül o kuralı
ne değiştirir ne de genişletir. Global fiyatlar emir kaynağı olamaz.

Kurallar:
- Yalnızca mevcut yerel, salt-okunur yardımcıları çağırır:
  ui.economic_calendar.today_events() ve ui.market_ticker.market_snapshot().
- Kendisi HTTP/WS isteği yapmaz; global Binance URL'si içermez.
- Veri yoksa veya hata oluşursa uydurmaz: available=False ve boş liste döner.
- Gizli anahtar veya kimlik bilgisi okumaz/tutmaz.
"""

from __future__ import annotations

from typing import Any

# Sözleşme sabitleri — değiştirilmemeli; testler ve arayüz bunları doğrular.
TRADING_RELEVANCE = "bağlam only"
ORDER_SOURCE = False
EXECUTION_RULE = "Türkiye'de tek yerden, tek kuralla işlem: Binance TR."
SOURCES = ("ui.economic_calendar.today_events", "ui.market_ticker.market_snapshot")

LIMITATIONS = (
    "Ücretsiz veri kaynakları ~15 dk gecikmeli olabilir; gerçek zamanlı değildir.",
    "Global fiyatlar ve makro olaylar emir kaynağı olamaz; yalnızca bağlam içindir.",
    "Bu modül emir üretmez/göndermez; TR işlemleri tek kuralla (Binance TR) yürür.",
    "Veri alınamazsa uydurulmaz: available=False ve boş listeler döndürülür.",
)

# borsapy EconomicCalendar .today() değerleri: high / mid / low (TR karşılıkları da kabul).
_IMPORTANCE_HIGH_MID = {"high", "mid", "yüksek", "orta"}


def _load_events() -> list[dict[str, Any]]:
    """Yerel makro takvim yardımcısından olayları okur; hata yutulur."""
    try:
        from ui.economic_calendar import today_events

        rows = today_events() or []
        return [dict(row) for row in rows if isinstance(row, dict)]
    except Exception:
        return []


def _load_market() -> list[dict[str, Any]]:
    """Yerel, salt-okunur piyasa anlık görüntüsünü okur; hata yutulur."""
    try:
        from ui.market_ticker import market_snapshot

        rows = market_snapshot() or []
        return [dict(row) for row in rows if isinstance(row, dict)]
    except Exception:
        return []


def context() -> dict[str, Any]:
    """Dünya gözlemini BAĞLAM olarak döndürür — asla emir değil.

    Dönüş sözlüğü her zaman aynı anahtarları içerir. Veri yoksa/hatalıysa
    ``available`` False olur ve listeler boş kalır; hiçbir değer uydurulmaz.
    """
    events = _load_events()
    macro = [
        event for event in events
        if str(event.get("Importance", "")).strip().lower() in _IMPORTANCE_HIGH_MID
    ]
    snapshot = _load_market()

    return {
        "available": bool(macro or snapshot),
        "order_source": ORDER_SOURCE,            # daima False
        "trading_relevance": TRADING_RELEVANCE,  # "bağlam only"
        "execution_rule": EXECUTION_RULE,
        "macro_events": macro,                   # yalnızca high / mid önem
        "events": macro,                         # kısa adla aynı listenin alias'ı
        "market_snapshot": snapshot,
        "data_age": None,                        # kaynaklar yaş bilgisi sunmuyor
        "data_age_note": (
            "Yerel yardımcılar veri yaşı sunmaz; yaş uydurulmaz. "
            "Ücretsiz akış ~15 dk gecikmeli olabilir."
        ),
        "sources": list(SOURCES),
        "limitations": list(LIMITATIONS),
    }
