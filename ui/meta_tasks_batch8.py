"""META 8. PARTİ — dayanıklılık ve sürüm dondurma (salt okunur, fail-closed).

1) Günlük sağlık kontrolü (self-check).
2) Günlük log yedeği + geri yükleme.
3) 3 kar odaklı sistemle karşılaştırma raporu verisi.
4) 30 günlük kağıt simülasyonu: sadece net + HODL.
5) Kararlı sürüm etiketi + testsiz değişiklik kilidi.

HARD RULES: emir YOK, ağ YOK, yazma YOK, canlı izin YOK, brüt kâr yok.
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


# G1 --------------------------------------------------------------------------
def health_check(
    processes_alive: Any, app_ok: Any, gate_ok: Any, edge_go: Any
) -> dict[str, Any]:
    if not isinstance(processes_alive, int) or not isinstance(app_ok, bool) or not isinstance(gate_ok, bool):
        return {"ok": False, "healthy": False, "reason": "health:veri_yok",
                "live_allowed": False}
    healthy = bool(processes_alive >= 4 and app_ok and gate_ok and edge_go is False)
    reasons = []
    if processes_alive < 4:
        reasons.append("surec_eksik")
    if not app_ok:
        reasons.append("uygulama_yok")
    if not gate_ok:
        reasons.append("kapı_açık")
    if edge_go is not False:
        reasons.append("edge_go_True")
    return {"ok": True, "healthy": healthy, "reasons": reasons,
            "checks": {"processes": processes_alive, "app": app_ok,
                       "gate": gate_ok, "edge_go": edge_go},
            "live_allowed": False}


# G2 --------------------------------------------------------------------------
def backup_restore(log_lines: Any, backup_lines: Any) -> dict[str, Any]:
    if not isinstance(log_lines, (list, tuple)) or not isinstance(backup_lines, (list, tuple)):
        return {"ok": False, "restored": False, "reason": "backup:veri_yok",
                "live_allowed": False}
    ok = bool(list(log_lines) == list(backup_lines))
    return {"ok": True, "restored": ok, "lines": len(backup_lines),
            "reason": "" if ok else "backup:uyusmuyor", "live_allowed": False}


# G3 --------------------------------------------------------------------------
COMPARISON = [
    {"system": "Grid (biz)", "strength": "maliyet+WF+önkayıt+çoklu kontrol",
     "weakness": "edge yok: 5/5 RED, HODL yenilemedi"},
    {"system": "Alım-satım sinyali (ML4T)", "strength": "IC + purged CV + DSR disiplini",
     "weakness": "bizde sinyal kalitesi ölçümü yeni, geçmiş veri az"},
    {"system": "Market making (AMM)", "strength": "maker fee + envanter skew",
     "weakness": "17/18 dolum aleyhe; kuyruk/adverse selection bizde de zayıf"},
]


def comparison_report() -> dict[str, Any]:
    return {"ok": True, "systems": len(COMPARISON), "rows": COMPARISON,
            "live_allowed": False}


# G4 --------------------------------------------------------------------------
def paper_30day(net_pct: Any, hodl_pct: Any, daily_logged: Any) -> dict[str, Any]:
    net, hodl = _finite(net_pct), _finite(hodl_pct)
    days = _finite(daily_logged)
    if net is None or hodl is None or days is None:
        return {"ok": False, "reason": "paper30:veri_yok", "live_allowed": False}
    return {
        "ok": True, "days": int(days),
        "net_pct": round(net, 6), "hodl_pct": round(hodl, 6),
        "excess_pct": round(net - hodl, 6),
        "verdict": "NO-GO" if (net <= 0 or net <= hodl) else "GO-ADAYI",
        "fields": ["net", "hodl"], "live_allowed": False,
    }


# G5 --------------------------------------------------------------------------
STABLE_TAG = "v1.0-stable-2026-11-24"


def release_lock(tests_passed: Any, dogrula_passed: Any, requested: bool = False) -> dict[str, Any]:
    if not isinstance(tests_passed, bool) or not isinstance(dogrula_passed, bool):
        return {"ok": False, "allowed": False, "reason": "release:veri_yok",
                "live_allowed": False}
    allowed = bool(tests_passed and dogrula_passed and requested)
    return {
        "ok": True, "tag": STABLE_TAG, "allowed": allowed,
        "reason": "" if allowed else "release:test_onayi_yok",
        "live_allowed": False,
    }
