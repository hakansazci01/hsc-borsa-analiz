"""Çizim seviyesinden fiyat alarmına köprü.

Grafik Stüdyo'da çizilen yatay seviye, mevcut izleme/alarm defterine
(`ui.watch_alerts`) kaydedilir. Emir YOK, otomatik işlem YOK, NO-GO korunur.
"""
from __future__ import annotations

from typing import Any


def yon(seviye: float, son_fiyat: float) -> str:
    """Seviye son fiyatın üstündeyse 'above', altındaysa (eşitse) 'below'."""
    return "above" if float(seviye) > float(son_fiyat) else "below"


def alarm_kur(kullanici: Any, sembol: str, seviye: Any,
              son_fiyat: Any) -> dict[str, Any]:
    """Seviyeyi alarm olarak kaydeder; sonuç kodu döner (metin değil)."""
    if not kullanici:
        return {"ok": False, "kod": "giris_gerekli", "yon": None}
    try:
        fiyat = float(seviye)
        son = float(son_fiyat)
    except (TypeError, ValueError):
        return {"ok": False, "kod": "gecersiz", "yon": None}
    if not (fiyat > 0 and son > 0):
        return {"ok": False, "kod": "gecersiz", "yon": None}
    sembol = str(sembol or "").strip().upper()
    if not sembol:
        return {"ok": False, "kod": "gecersiz", "yon": None}
    y = yon(fiyat, son)
    from ui import watch_alerts

    watch_alerts.add_alert(kullanici, sembol, y, fiyat)
    return {"ok": True, "kod": "kuruldu", "yon": y, "sembol": sembol,
            "seviye": fiyat, "verdict": "NO-GO", "live_allowed": False}
