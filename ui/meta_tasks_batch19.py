"""META 19. PARTİ — hata mesajı, haftalık kart, ikon tutarlılığı, sağlık rozeti, tam akış.

1) Giriş hata mesajı sade ve doğru görünüm.
2) Haftalık özet kartı verisi.
3) İkon/butun boyut tutarlılığı.
4) Sağlık rozeti (yeşil/kırmızı) — yeşil = NO-GO değil, sistem sağlıklı.
5) Misafir + girişli + izleme tek akış.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any


def _finite(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def login_error_message(error: Any) -> dict[str, Any]:
    text = str(error or "").strip()
    if not text:
        return {"ok": False, "message": "Giriş başarısız.", "visible": True,
                "live_allowed": False}
    # Kullanıcıya ham istisna gösterilmez; sade, tr, uzunluk sınırlı.
    clean = text.split("\n")[0][:120]
    return {"ok": True, "message": clean, "visible": True,
            "sade": len(clean) <= 120 and "Traceback" not in clean,
            "live_allowed": False}


def weekly_card(net_pct: Any, hodl_pct: Any, durum: str) -> dict[str, Any]:
    n, h = _finite(net_pct), _finite(hodl_pct)
    if n is None or h is None:
        return {"ok": False, "reason": "weekly:veri_yok", "live_allowed": False}
    return {"ok": True, "net_pct": n, "hodl_pct": h,
            "durum": str(durum or "DURAKLAT")[:20],
            "verdict": "NO-GO" if n <= 0 else "GO-ADAYI",
            "live_allowed": False}


ICON_SIZE = 18


def icon_consistency(sizes: Any) -> dict[str, Any]:
    if not isinstance(sizes, (list, tuple)) or not sizes:
        return {"ok": False, "consistent": False, "reason": "icon:veri_yok",
                "live_allowed": False}
    values = [_finite(s) for s in sizes]
    if any(v is None for v in values):
        return {"ok": False, "consistent": False, "reason": "icon:bozuk",
                "live_allowed": False}
    consistent = all(abs(v - ICON_SIZE) < 1e-9 for v in values)  # type: ignore[operator]
    return {"ok": True, "expected": ICON_SIZE, "count": len(values),
            "consistent": consistent, "live_allowed": False}


def health_badge(processes: Any, app_ok: Any, gate_ok: Any) -> dict[str, Any]:
    ok = bool(isinstance(processes, int) and processes >= 4 and app_ok and gate_ok)
    return {"ok": True if isinstance(processes, int) else False,
            "badge": "YESIL" if ok else "KIRMIZI",
            "healthy": ok, "note": "sistem sagligi; edge NO-GO'dan bagimsiz",
            "live_allowed": False}


def full_flow(guest: bool, logged_in: bool, monitoring: bool) -> dict[str, Any]:
    steps = {"misafir": guest, "girisli_kullanici": logged_in, "izleme": monitoring}
    return {"ok": True, "steps": steps, "all_ok": all(steps.values()),
            "live_opened": False, "live_allowed": False}
