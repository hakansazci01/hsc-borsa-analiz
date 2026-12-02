"""
Otonom sistem bildirimleri — yalnızca GERÇEK olaylarda çalışır.

Olaylar:
- Karar CLOSED -> OPEN değişimi (edge + rejim oluştu, motor açıldı)
- Gerçek emir atıldı / reddedildi
- Kill switch veya sistem hatası

Bildirim başarısızlığı işlemi ASLA engellemez (fail-open notification).
Konu config.yaml alerts.ntfy_topic içinden okunur.
"""

from __future__ import annotations

from typing import Any

from ui import notify


def _topic() -> str:
    try:
        from ui.core import default_settings

        return str(default_settings().get("alerts", {}).get("ntfy_topic", "") or "")
    except Exception:
        return ""


def _settings(settings: dict[str, Any] | None = None) -> dict[str, Any]:
    """Ayarları tek yerden oku. `settings` verilirse test override'ıdır."""
    if settings is not None:
        return settings
    try:
        import streamlit as st

        runtime = st.session_state.get("settings")
        if runtime:
            return runtime
    except Exception:
        pass
    try:
        from ui.core import default_settings

        return default_settings()
    except Exception:
        return {}


def enabled(settings: dict[str, Any] | None = None) -> bool:
    """GİZLİLİK KİLİDİ: en az bir dış bildirim kanalı açık mı?"""
    alerts = (_settings(settings).get("alerts") or {})
    return any(
        bool(alerts.get(key, False))
        for key in ("ntfy_enabled", "telegram_enabled", "email_enabled")
    )


def alert(title: str, message: str, settings: dict[str, Any] | None = None) -> bool:
    """Gerçek olay bildirimi gönderir; kapalı kanallarda AĞA ÇIKMAZ.

    Hata yutulur, işlem etkilenmez. Doğrudan `send_ntfy` yerine merkezi
    `notify.send_notification` kullanılır; kanal bazlı enabled bayrakları
    orada bir kez daha kontrol edilir. Testler `settings=` enjekte edebilir.
    """
    settings = _settings(settings)
    if not enabled(settings):
        return False
    try:
        # Bölüm 7: finansal alan taşıyan satırlar merkezi olarak ayıklanır.
        results = notify.send_notification(notify.status_only(f"{title}\n{message}"), settings)
        return any(ok for _channel, ok, _detail in results)
    except Exception:
        return False


def decision_alert(decision: str, reasons: list[str], robust: int, accuracy: dict[str, Any]) -> None:
    """Karar durumu bildirilir; edge/test sayısı/nedenler dışa sızmaz."""
    msg = (
        f"KARAR: {decision}\n"
        + ("KOŞULLAR DEĞERLENDİRİLDİ" if reasons else "TÜM KOŞULLAR SAĞLANDI")
    )
    alert("HSC Otonom Karar", msg)


def order_alert(symbol: str, side: str, qty: float, price: float,
                ok: bool, detail: str = "") -> None:
    """Yalnızca emir DURUMU gönderilir; sembol/adet/fiyat/detail ASLA gönderilmez.

    Parametreler çağrı uyumluluğu için korunur, bildirim metnine girmez.
    """
    status = "GERÇEK EMİR İLETİLDİ" if ok else "EMİR REDDEDİLDİ"
    alert("HSC CANLI İŞLEM", status)
