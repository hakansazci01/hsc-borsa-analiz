# -*- coding: utf-8 -*-
"""HATA YALITIMI — tek kontrol çökerse diğerleri çalışmaya devam eder.

Meta ::HATIRLAT30: 39 kontrol tek sayfada; tek hata tüm KÂR MERKEZİ'ni
çökertirse denetim kaybolur. Bu modül güvenli çağrı sarmalayıcısı sağlar.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any


def safe(label: str, fn: Any, default: Any = None) -> dict[str, Any]:
    """Tek kontrolü izole çağır — hata olursa kaydet, diğerlerini engelleme."""
    if not callable(fn):
        return {"ok": False, "label": label, "error": "callable_yok",
                "value": default, "live_allowed": False}
    try:
        value = fn()
        return {"ok": True, "label": label, "value": value,
                "error": "", "live_allowed": False}
    except Exception as exc:
        return {"ok": False, "label": label,
                "error": f"{type(exc).__name__}: {str(exc)[:120]}",
                "value": default, "live_allowed": False}


def isolate(checks: Any) -> dict[str, Any]:
    """[(label, callable), ...] listesini bağımsız çalıştır."""
    results = []
    for item in checks or []:
        if not isinstance(item, (tuple, list)) or len(item) < 2:
            continue
        label, fn = item[0], item[1]
        default = item[2] if len(item) > 2 else None
        results.append(safe(str(label), fn, default))
    ok_count = sum(1 for r in results if r["ok"])
    return {"ok": True, "results": results, "total": len(results),
            "ok_count": ok_count, "failed": len(results) - ok_count,
            "live_allowed": False}


def audit(results: Any) -> dict[str, Any]:
    """İzolasyon denetimi — hata varsa ilgili kontrol geçersiz, NO-GO."""
    items = list(results or [])
    bad = [r for r in items if isinstance(r, dict) and not r.get("ok")]
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "checks": len(items), "failed": len(bad),
            "failed_labels": [r.get("label") for r in bad][:10],
            "reason": ("izole hata yalnızca ilgili kontrolü düşürür; "
                       "diğer kanıtlar ayakta kalır, karar NO-GO"),
            "live_allowed": False}
