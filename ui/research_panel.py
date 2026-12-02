"""META YENİ GÖREV — araştırma özet paneli, açıklamalar, otomatik tekrar, kilit.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

METHODS = {
    "hac": "Örtüşen getirilerin şişirdiği t-stat'ı Newey-West HAC ile düzeltir.",
    "pbo": "CSCV ile aşırı uyum olasılığını ölçer; yüksekse NO-GO.",
    "holm": "Çoklu testlerde aile-wise hata oranını kontrol eder.",
}


def summary_panel(results: Any) -> dict[str, Any]:
    if not isinstance(results, dict) or not results:
        return {"ok": False, "shown": 0, "reason": "panel:veri_yok", "live_allowed": False}
    filled = {k: v for k, v in results.items() if v is not None and str(v).strip()}
    return {"ok": True, "methods": filled, "shown": len(filled),
            "all_no_go": all(str(v).upper() == "NO-GO" for v in filled.values()),
            "live_allowed": False}


def method_descriptions(keys: Any) -> dict[str, Any]:
    if not isinstance(keys, (list, tuple)) or not keys:
        return {"ok": False, "described": 0, "reason": "aciklama:veri_yok",
                "live_allowed": False}
    missing = [k for k in keys if k not in METHODS or not METHODS[k].strip()]
    return {"ok": True, "descriptions": METHODS, "described": len(keys) - len(missing),
            "missing": missing, "live_allowed": False}


def auto_rerun(new_data: bool, last_results: Any) -> dict[str, Any]:
    ran = bool(new_data and isinstance(last_results, dict))
    return {"ok": True, "rerun": ran, "trigger": "yeni veri" if ran else "yok",
            "note": "yeni veri gelince HAC/PBO/Holm otomatik tekrarlanır",
            "live_allowed": False}


def live_lock(results: Any) -> dict[str, Any]:
    if not isinstance(results, dict) or not results:
        return {"ok": False, "locked": False, "reason": "kilit:veri_yok", "live_allowed": False}
    blocked = all(str(v).upper() == "NO-GO" for v in results.values() if v is not None)
    return {"ok": True, "blocked": blocked,
            "reason": "NO-GO kanıtı canlı açışı engeller" if blocked else "incelenecek",
            "live_allowed": False}


def full_summary(panel: Any, desc: Any, lock: Any) -> dict[str, Any]:
    checks = {"panel": bool(panel and panel.get("ok")),
              "aciklama": bool(desc and desc.get("ok")),
              "kilit": bool(lock and lock.get("blocked"))}
    return {"ok": True, "checks": checks, "all_ok": all(checks.values()),
            "verdict": "NO-GO", "live_allowed": False, "return_to_meta": True}
