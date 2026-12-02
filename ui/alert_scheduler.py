# -*- coding: utf-8 -*-
"""::DEV141 — SUNUCU TARAFI alarm değerlendirmesi.

Araştırma (2026): iyi uygulamalar alarmları sunucuda kontrol eder; yalnızca
uygulama açıkken kontrol eden çözümler kullanıcı uzaktayken hareketi kaçırır.

Bu modül backend sürecinde 60 sn'de bir çağrılır. Kullanıcı bazlı kuyruk
(DEV110), 10 dk bildirim TTL'si (DEV107), fiyat önbelleği (DEV135) ve
NO-GO / emir YOK kuralları aynen korunur. Harici bildirim API'si YOK.
"""
from __future__ import annotations

import time
from typing import Any

from ui import auth

_LAST_ERROR: dict[str, Any] | None = None
_RUNS = 0
_ERRORS = 0
_LOCAL_ERRORS = 0  # ::DEV178 ana betikteki yerel alarm yolu
_LOCAL_LAST: dict[str, Any] | None = None


def note_local_error(exc: Any) -> None:
    """::DEV178 — sessiz `except: pass` yerine gözlemlenebilir hata kaydı."""
    global _LOCAL_ERRORS, _LOCAL_LAST
    _LOCAL_ERRORS += 1
    _LOCAL_LAST = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                   "kind": type(exc).__name__, "detail": str(exc)[:160]}


def status() -> dict[str, Any]:
    """Sunucu + yerel alarm yollarının son durumu (denetim amaçlı)."""
    return {"ok": True, "runs": _RUNS, "errors": _ERRORS,
            "last_error": _LAST_ERROR, "local_errors": _LOCAL_ERRORS,
            "last_local_error": _LOCAL_LAST, "live_allowed": False}


def run_once() -> dict[str, Any]:
    global _LAST_ERROR, _RUNS, _ERRORS
    _RUNS += 1
    from ui import alert_feed, alert_text, audit_log
    from ui import mirror_sequence as ms, session_mirror as sm
    from ui import watch_alerts as wa

    accounts = auth._load_accounts()
    fired_total = 0
    for user in accounts:
        try:
            # Alarmı olmayan kullanıcı için ağa çıkma (DEV143).
            if not alert_feed.pending_symbols(user):
                continue
            prices = alert_feed.price_map(user)
            fired = wa.evaluate(user, prices)
            if not fired:
                continue
            device = ms.load_device(user) or sm.DEVICE_DESKTOP
            other = (sm.DEVICE_MOBILE if device == sm.DEVICE_DESKTOP
                     else sm.DEVICE_DESKTOP)
            for alert in fired[:3]:
                # ::DEV173 — kuyruk ve denetim TEK bileşik anahtarı paylaşır.
                key = ms.notify_key(alert, other, user)
                ms.enqueue(device, other, "alert_notify",
                           alert_text.message(alert), user=user,
                           idempotency_key=key)
                audit_log.append(user, "FIYAT_ALARMI_TETIKLENDI", {
                    "decision": "NO-GO", "source": "sunucu_zamanlayici",
                    "symbol": alert.get("symbol", ""),
                    "threshold": alert.get("threshold", ""),
                    "fired_price": alert.get("fired_price", ""),
                    "idempotency_key": key,
                })
            fired_total += len(fired)
        except Exception as exc:
            # ::DEV152 — sessiz hata yok; sayaç + son hata gözlemlenebilir.
            _LAST_ERROR = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                           "kind": type(exc).__name__, "detail": str(exc)[:160]}
            _ERRORS += 1
            continue  # bir kullanıcı hatası diğerlerini engellemez
    return {"ok": True, "users": len(accounts), "fired": fired_total,
            "go": False, "verdict": "NO-GO", "live_allowed": False}
