# -*- coding: utf-8 -*-
"""GÜVENLİK ROTASYONU — API anahtarı ne sıklıkla döndürülüyor, test var mı?

Meta ::HATIRLAT50: güvenlik denetimi rotasyon gerekir dedi ama rotasyon
ölçülmedi. Mevcut `ui/secret_policy.py` kayıtlarına dayalı denetim.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok. Anahtar değeri
okunmaz / loglanmaz, yalnızca tarih.
"""

from __future__ import annotations

from typing import Any

from ui import secret_policy as sp

POLICY_DAYS = 90.0
SERVICES = ("binance_tr", "ntfy", "telegram", "email")


def check(service: str, policy_days: float = POLICY_DAYS) -> dict[str, Any]:
    days = sp.days_since(service)
    if days is None:
        return {"ok": True, "service": service, "rotated": False,
                "days": None, "due": True, "reason": "rotasyon kaydı yok",
                "live_allowed": False}
    due = float(days) > float(policy_days)
    return {"ok": True, "service": service, "rotated": True, "days": days,
            "due": due, "reason": "süresi doldu" if due else "geçerli",
            "live_allowed": False}


def rotate(service: str) -> dict[str, Any]:
    """Rotasyonu kaydet (anahtarın kendisi burada değil, kullanıcı belirler)."""
    from datetime import date
    try:
        sp.record(service, date.today())
    except Exception as exc:
        return {"ok": False, "reason": f"rotasyon:{type(exc).__name__}",
                "live_allowed": False}
    return {"ok": True, "service": service, "live_allowed": False}


def test_rotation_dry_run() -> dict[str, Any]:
    """Rotasyon mekanizmasının varlığını doğrula — üretim defterine YAZMAZ."""
    ok = callable(getattr(sp, "record", None)) and callable(getattr(sp, "days_since", None))
    return {"ok": ok, "note": "kuru test; gerçek anahtar/defter değişmez",
            "live_allowed": False}


def audit(services: Any = None) -> dict[str, Any]:
    names = list(services or SERVICES)
    rows = [check(str(s)) for s in names]
    due = [r["service"] for r in rows if r["due"]]
    dry = test_rotation_dry_run()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "services": len(rows), "due": due,
            "dry_run_ok": dry["ok"],
            "reason": ("rotasyon denetimi sızıntı riskini azaltır; "
                       "karar vermez, NO-GO korunur"),
            "live_allowed": False}
