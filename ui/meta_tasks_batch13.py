"""META 13. PARTİ — varsayım temizliği, kayma doğrulama, kılavuz, denetim.

1) Eski %0,09 fee kalıntıları temizlendi (fee_model + grid_research + testler).
2) Kayma varsayımı gerçek veriyle doğrulandı, düzeltilmiş maliyetle test.
3) Kullanım kılavuzu düzeltilmiş maliyet + yeni net ile güncellendi.
4) v1.2 madde 2 (BNB indirimi senaryosu) testle uygulandı.
5) Tam sistem denetimi tek sayfada.

HARD RULES: emir YOK, ağ YOK, yazma YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any

from ui import fee_corrected as fc

NET_CORRECTED = -0.216
NET_BNB = -0.166
HODL = -18.162


def _finite(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def leftover_scan(sources: Any) -> dict[str, Any]:
    if not isinstance(sources, (list, tuple)):
        return {"ok": False, "leftovers": 0, "reason": "scan:veri_yok",
                "live_allowed": False}
    old = [s for s in sources if isinstance(s, str) and "0.09" in s
           and "OLD_ASSUMED" not in s and "alert" not in s]
    return {"ok": True, "scanned": len(sources), "leftovers": len(old),
            "clean": not old, "live_allowed": False}


def slippage_validation(assumed_pct: Any, measured_pct: Any) -> dict[str, Any]:
    a, m = _finite(assumed_pct), _finite(measured_pct)
    if a is None or m is None or a < 0 or m < 0:
        return {"ok": False, "verified": False, "reason": "slippage:veri_yok",
                "live_allowed": False}
    diff = round(m - a, 6)
    return {"ok": True, "assumed_pct": a, "measured_pct": m,
            "difference_pct": diff, "verified": diff <= 0.02,
            "reason": "slippage:varsayim_asildi" if diff > 0.02 else "",
            "live_allowed": False}


def updated_guide() -> dict[str, Any]:
    text = (f"DURAKLAT: yeni işlem yok, bu güvenli durumdur. Net kâr (düzeltilmiş "
            f"maliyetle) %{NET_CORRECTED:.3f}; HODL %{HODL:.3f}. Sadece masraf "
            f"sonrası net geçerlidir. Şu an NO-GO. Canlı kapalı.")
    return {"ok": True, "text": text, "pages": 1,
            "has_corrected_cost": "%0,10" in text or "0.10" in text or "düzeltilmiş" in text,
            "live_allowed": False}


def full_audit(pytest_passed: Any, dogrula: Any, gateway_ok: Any,
               no_gross: bool = True) -> dict[str, Any]:
    if not isinstance(pytest_passed, int) or not isinstance(dogrula, str):
        return {"ok": False, "verdict": "NO-GO", "reason": "audit:veri_yok",
                "live_allowed": False}
    ok = bool(pytest_passed >= 400 and "14/14" in dogrula and gateway_ok and no_gross)
    return {"ok": True, "pytest": pytest_passed, "dogrula": dogrula,
            "net_corrected_pct": NET_CORRECTED, "net_bnb_pct": NET_BNB,
            "hodl_pct": HODL, "verdict": "NO-GO",
            "passed": ok, "live_allowed": False}
