"""META YENİ GÖREVLER — PBO, Hansen-Hodrick, rolling IC, Holm, özet rapor.

İnternet kaynakları: ML4T Diagnostic, Hansen-Hodrick 1980, Holm 1979.
HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any

from ui import signal_quality_hac as hac


def pbo_report(pbo: Any, threshold: float = 0.10) -> dict[str, Any]:
    """ML4T PBO/CSCV: yüksek PBO -> NO-GO."""
    p = hac._array([pbo]) if pbo is not None else []
    if len(p) == 0 or not math.isfinite(p[0]):
        return {"ok": False, "verdict": "NO-GO", "reason": "pbo:veri_yok",
                "live_allowed": False}
    value = float(p[0])
    fail = bool(value >= threshold)
    return {"ok": True, "pbo": value, "max_pbo": threshold,
            "verdict": "NO-GO" if fail else "GO-ADAYI",
            "reason": "PBO>=0.10 — aşırı uyum" if fail else "",
            "live_allowed": False}


def overlapping_return_correction(horizon: int, n: int) -> dict[str, Any]:
    """Hansen-Hodrick: örtüşen h-bar return -> etkin örneklem n/h, t/sqrt(h)."""
    if horizon < 1 or n < horizon:
        return {"ok": False, "reason": "hh:veri_yok", "live_allowed": False}
    effective = n / horizon
    return {"ok": True, "horizon": horizon, "n": n,
            "effective_n": round(effective, 2),
            "t_correction": round(math.sqrt(horizon), 4),
            "note": "t_honest ≈ t_naive / sqrt(h) — HAC ile tutarlı",
            "live_allowed": False}


def rolling_ic_panel(ic_series: Any, window: int = 20) -> dict[str, Any]:
    r = hac.rolling_ic_stability(ic_series, window)
    return {"ok": r["ok"], "panel": "Rolling IC (ana panel)", **r}


def multiple_testing_report(p_values: Any) -> dict[str, Any]:
    r = hac.holm_correction(p_values)
    any_sig = r.get("any_significant", False)
    return {"ok": r["ok"], "adjusted": r.get("adjusted", {}),
            "any_significant": any_sig,
            "verdict": "NO-GO" if not any_sig else "GO-ADAYI",
            "note": "Holm sonrası hiçbir sinyal anlamlı değilse NO-GO",
            "live_allowed": False}


def research_summary(hac_stats: Any, pbo: Any, holm: Any) -> dict[str, Any]:
    h_ok = bool(hac_stats and not hac_stats.get("significant"))
    p_ok = bool(pbo and pbo.get("verdict") == "NO-GO")
    m_ok = bool(holm and not holm.get("any_significant"))
    all_no_go = h_ok and p_ok and m_ok
    return {
        "ok": True,
        "hac_significant": bool(hac_stats and hac_stats.get("significant")),
        "pbo_verdict": pbo.get("verdict") if pbo else None,
        "holm_any_significant": bool(holm and holm.get("any_significant")),
        "verdict": "NO-GO" if all_no_go else "İNCELENECEK",
        "note": "HAC + PBO + Holm üçü birden NO-GO diyorsa karar kesinleşir",
        "live_allowed": False,
    }
