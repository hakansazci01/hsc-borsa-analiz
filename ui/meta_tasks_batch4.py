"""META 4. PARTİ — sağlamlık ve günlük rapor (salt okunur, fail-closed).

1) 15 dk gecikmeli veride dolum YOK (kanıt testi).
2) İnternet kesintisinde tekil emir kimliği — aynı emir iki kez GİTMEZ.
3) Ani fiyat boşluğunda spread kapısı + aralık dışı kuralı BİRLİKTE.
4) Kullanıcı yokken DURAKLAT kilidi — manuel reset olmadan DEVAM YOK.
5) Günlük rapor: sadece net kâr + HODL + DURAKLAT nedeni.

HARD RULES: emir YOK, ağ YOK, yazma YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import hashlib
import json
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


# G1 --------------------------------------------------------------------------
def delayed_fill_allowed(age_min: Any, threshold_min: float = 15.0) -> dict[str, Any]:
    age = _finite(age_min)
    if age is None or age < 0:
        return {"ok": False, "fill_allowed": False, "reason": "delay:veri_yok",
                "live_allowed": False}
    allowed = bool(age <= threshold_min)
    return {"ok": True, "fill_allowed": allowed, "age_min": age,
            "threshold_min": threshold_min,
            "reason": "" if allowed else "delay:15dk_asildi_dolum_yok",
            "live_allowed": False}


# G2 --------------------------------------------------------------------------
def order_id(symbol: str, side: str, qty: Any, price: Any, intent: str) -> str | None:
    try:
        payload = json.dumps([str(symbol), str(side), float(qty), float(price), str(intent)],
                             ensure_ascii=False, separators=(",", ":"))
    except (TypeError, ValueError):
        return None
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:32]


def is_duplicate(known_ids: Any, candidate: Any) -> dict[str, Any]:
    known = set(known_ids or []) if isinstance(known_ids, (list, tuple, set)) else set()
    dup = candidate in known
    return {"ok": True, "duplicate": dup,
            "reason": "order:zaten_gonderildi" if dup else "", "live_allowed": False}


# G3 --------------------------------------------------------------------------
def gap_combined(
    price_before: Any, price_after: Any, spread_pct: Any, median_spread_pct: Any,
    anchor: Any, gap_pct: Any, layers: Any,
) -> dict[str, Any]:
    pb, pa, sp, med, a, g, n = (_finite(x) for x in
                               (price_before, price_after, spread_pct,
                                median_spread_pct, anchor, gap_pct, layers))
    if any(v is None for v in (pb, pa, sp, med, a, g, n)) or med <= 0 or g <= 0 or n < 1:
        return {"ok": False, "new_layer_allowed": False, "close_all": True,
                "reason": "gap:veri_yok", "live_allowed": False}
    spread_block = sp > med * 1.2
    half = g * n
    outside = bool(pa < a * (1 - half) or pa > a * (1 + half))
    jump = abs(pa - pb) / pb * 100.0 if pb > 0 else 0.0
    blocked = spread_block or outside
    return {
        "ok": True, "price_jump_pct": round(jump, 6),
        "spread_gate_triggered": spread_block, "out_of_range_triggered": outside,
        "new_layer_allowed": not blocked, "close_all": blocked,
        "reason": ("gap:spread_veya_bant_korumasi" if blocked else ""),
        "live_allowed": False,
    }


# G4 --------------------------------------------------------------------------
def stays_paused(current: str, *, manual_reset: bool = False, shadow_ready: bool = False) -> dict[str, Any]:
    state = str(current or "").strip().upper()
    if state not in ("DEVAM", "DURAKLAT", "KAPAT"):
        state = "DURAKLAT"
    if state == "KAPAT":
        return {"state": "KAPAT", "manual_reset_required": True,
                "auto_resume": False, "live_allowed": False}
    auto = bool(manual_reset and shadow_ready)
    return {
        "state": "DEVAM" if auto else "DURAKLAT",
        "manual_reset_required": not manual_reset,
        "auto_resume": False,
        "reason": "" if auto else "kullanici_yok -> DURAKLAT kilidi",
        "live_allowed": False,
    }


# G5 --------------------------------------------------------------------------
def daily_report(net_pct: Any, hodl_pct: Any, pause_reason: Any) -> dict[str, Any]:
    net, hodl = _finite(net_pct), _finite(hodl_pct)
    return {
        "net_kar": f"{net:.4f}%" if net is not None else "—",
        "hodl_karsilastirma": f"{hodl:.4f}%" if hodl is not None else "—",
        "duraklatma_nedeni": str(pause_reason or "—")[:200],
        "verdict": "NO-GO" if (net is None or net <= 0) else "GO-ADAYI",
        "live_allowed": False,
    }
