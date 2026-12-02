"""META YENİ GÖREV — mobil açıklama, kılavuz, canlı güncelleme, günlük kilit.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

METHODS = {"HAC": "Örtüşen getiri t-stat'ını düzeltir",
           "PBO": "Aşırı uyum olasılığını ölçer",
           "Holm": "Çoklu test hatasını kontrol eder"}


def mobile_descriptions(names: Any) -> dict[str, Any]:
    if not isinstance(names, (list, tuple)) or not names:
        return {"ok": False, "shown": 0, "reason": "mobil:veri_yok", "live_allowed": False}
    shown = [n for n in names if n in METHODS]
    return {"ok": True, "shown": len(shown), "descriptions": METHODS,
            "all_shown": len(shown) == len(METHODS), "live_allowed": False}


def guide_updated(text: Any) -> dict[str, Any]:
    s = str(text or "")
    ok = bool("NO-GO" in s and ("HAC" in s or "Araştırma" in s or "arastirma" in s))
    return {"ok": True, "updated": ok, "chars": len(s), "live_allowed": False}


def auto_update_on_data(new_data: bool, before: Any, after: Any) -> dict[str, Any]:
    updated = bool(new_data and before != after)
    return {"ok": True, "updated": updated, "reason": "yeni veri -> panel güncellendi" if updated else "",
            "live_allowed": False}


def daily_lock_log(entries: Any) -> dict[str, Any]:
    if not isinstance(entries, (list, tuple)) or not entries:
        return {"ok": False, "logged": False, "reason": "kilit:veri_yok", "live_allowed": False}
    ok = all(isinstance(e, dict) and e.get("locked") is True for e in entries)
    return {"ok": True, "days": len(entries), "logged": ok, "live_allowed": False}


def full_research_checks(checks: Any) -> dict[str, Any]:
    if not isinstance(checks, dict) or not checks:
        return {"ok": False, "all_ok": False, "reason": "kontrol:veri_yok", "live_allowed": False}
    return {"ok": True, "checks": checks, "all_ok": all(bool(v) for v in checks.values()),
            "verdict": "NO-GO", "return_to_meta": True, "live_allowed": False}
