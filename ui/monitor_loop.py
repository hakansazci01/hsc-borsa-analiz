"""İZLEME DÖNGÜSÜ — Meta 15. parti (salt okunur, fail-closed, emir YOK).

1) Fee/spread ölçüp izleme dosyasına yazma (caller dosyaya yazar, modül saf).
2) Günlük grid neti vs HODL raporu.
3) Resmi fee değişim uyarısı.
4) 7/7 GO koşulu sağlanırsa canlı AÇMADAN uyarı.
5) İzleme modunda emir gönderilmediği kanıtı (kağıt kilit).

HARD RULES: emir YOK, ağ YOK, secret YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
import time
from typing import Any


def _finite(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def hourly_sample(fee_pct: Any, spread_pct: Any, *, now: Any = None) -> dict[str, Any]:
    fee, spread = _finite(fee_pct), _finite(spread_pct)
    ts = _finite(now)
    ts = ts if ts is not None else time.time()
    if fee is None or spread is None or fee < 0 or spread < 0:
        return {"ok": False, "reason": "monitor:veri_yok", "orders": 0,
                "live_allowed": False}
    return {"ok": True, "at": ts, "fee_pct": fee, "spread_pct": spread,
            "record": {"at": ts, "fee_pct": fee, "spread_pct": spread,
                       "orders": 0, "live_allowed": False},
            "orders": 0, "live_allowed": False}


def daily_net_vs_hodl(grid_net_pct: Any, hodl_pct: Any) -> dict[str, Any]:
    g, h = _finite(grid_net_pct), _finite(hodl_pct)
    if g is None or h is None:
        return {"ok": False, "reason": "daily:veri_yok", "live_allowed": False}
    return {"ok": True, "grid_net_pct": g, "hodl_pct": h,
            "excess_pct": round(g - h, 6),
            "beats_hodl": bool(g > h), "absolute_profit": bool(g > 0),
            "live_allowed": False}


def official_fee_change(old_pct: Any, new_pct: Any) -> dict[str, Any]:
    a, b = _finite(old_pct), _finite(new_pct)
    if a is None or b is None or a < 0 or b < 0:
        return {"ok": False, "alert": True, "reason": "fee_change:veri_yok",
                "live_allowed": False}
    changed = abs(b - a) > 1e-9
    lower = bool(b < a)
    return {"ok": True, "old_pct": a, "new_pct": b, "changed": changed,
            "alert": changed, "lower": lower,
            "reason": ("fee:degisti" + ("_dustu" if lower else "_yukseldi")) if changed else "",
            "live_allowed": False}


def all_conditions_alert(results: Any) -> dict[str, Any]:
    if not isinstance(results, (list, tuple)) or not results:
        return {"ok": False, "all_met": False, "alert": False, "live_allowed": False}
    met = all(bool(r) for r in results)
    return {"ok": True, "conditions": len(results), "all_met": met,
            "alert": met, "live_opened": False,
            "reason": "kosullar_tamam — SADECE UYARI, canli kapali" if met else "",
            "live_allowed": False}


def paper_lock(orders_attempted: Any, orders_sent: Any) -> dict[str, Any]:
    att, sent = _finite(orders_attempted), _finite(orders_sent)
    if att is None or sent is None or att < 0 or sent < 0:
        return {"ok": False, "verified": False, "reason": "paper_lock:veri_yok",
                "live_allowed": False}
    clean = bool(sent == 0)
    return {"ok": True, "orders_attempted": int(att), "orders_sent": int(sent),
            "verified": clean, "reason": "" if clean else "paper_lock:EMIR_GONDERILDI",
            "live_allowed": False}
