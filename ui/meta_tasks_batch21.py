"""META 21. PARTİ — mobil, rapor dışa aktarma, animasyon, yedek butonu, regresyon.

1) Mobil ana panel sade görünüm + butonlar.
2) Rapor dışa aktarma (CSV) verisi.
3) Yükleme animasyonu tutarlılığı.
4) Tek tıkla yedek butonu verisi (gerçek yazma YOK — sadece niyet).
5) Tam regresyon akışı.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

MOBILE_FIELDS = ("durum", "net", "neden")
LOADING_KEY = "softIn"
LOADING_MS = 380


def mobile_panel(fields: Any, buttons_ok: bool) -> dict[str, Any]:
    if not isinstance(fields, (dict, list, tuple)):
        return {"ok": False, "sade": False, "reason": "mobil:veri_yok",
                "live_allowed": False}
    present = set(fields.keys()) if isinstance(fields, dict) else set(fields)
    sade = bool(present == set(MOBILE_FIELDS) and buttons_ok)
    return {"ok": True, "fields": sorted(present), "buttons_ok": bool(buttons_ok),
            "sade": sade, "live_allowed": False}


def export_report(rows: Any, fmt: str = "csv") -> dict[str, Any]:
    if not isinstance(rows, (list, tuple)):
        return {"ok": False, "exported": False, "reason": "export:veri_yok",
                "live_allowed": False}
    if fmt.lower() != "csv":
        return {"ok": False, "exported": False, "reason": "export:format",
                "live_allowed": False}
    return {"ok": True, "format": "csv", "rows": len(rows), "exported": bool(rows),
            "live_allowed": False}


def loading_consistency(pages: Any) -> dict[str, Any]:
    if not isinstance(pages, (dict, list, tuple)):
        return {"ok": False, "consistent": False, "reason": "loading:veri_yok",
                "live_allowed": False}
    values = list(pages.values()) if isinstance(pages, dict) else list(pages)
    bad = [v for v in values if v != f"{LOADING_KEY}:{LOADING_MS}ms"]
    return {"ok": True, "pages": len(values), "expected": f"{LOADING_KEY}:{LOADING_MS}ms",
            "inconsistent": bad, "consistent": not bad, "live_allowed": False}


def backup_button(state: str = "DURAKLAT") -> dict[str, Any]:
    return {"ok": True, "button": "Yedek Al", "state": state,
            "action": "sadece niyet kaydı — dosya yazımı caller'da",
            "live_allowed": False}


def full_regression(login: bool, mobil: bool, plugins: bool, charts: bool,
                    monitoring: bool) -> dict[str, Any]:
    steps = {"giris": login, "mobil": mobil, "eklentiler": plugins,
             "grafikler": charts, "izleme": monitoring}
    return {"ok": True, "steps": steps, "all_ok": all(steps.values()),
            "live_opened": False, "live_allowed": False}
