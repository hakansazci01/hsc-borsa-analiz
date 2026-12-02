"""META 7. PARTİ — son denetim ve başyapıt bitişi (salt okunur, fail-closed).

1) Sıfır bakiye -> çökmeden DURAKLAT.
2) 1 saatte %20 sıçrama -> yeni kademe YOK.
3) Tüm modüllerin test kapsamı — tek sayfalık denetim raporu verisi.
4) Tek sayfalık sade kullanım kılavuzu (sadece DURAKLAT ne demek / ne yapılır).
5) Görsel denetim: aynı tasarım dili + bozuk yazı yok.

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
def zero_balance_state(balance_try: Any) -> dict[str, Any]:
    bal = _finite(balance_try)
    if bal is None or bal <= 0:
        return {"ok": True, "state": "DURAKLAT", "crashed": False,
                "reason": "bakiye<=0 — yeni emir yok", "live_allowed": False}
    return {"ok": True, "state": "DEVAM-ADAYI", "crashed": False,
            "reason": "", "live_allowed": False}


# G2 --------------------------------------------------------------------------
def price_jump_guard(price_before: Any, price_after: Any, jump_pct: float = 20.0) -> dict[str, Any]:
    a, b, lim = _finite(price_before), _finite(price_after), _finite(jump_pct)
    if a is None or b is None or a <= 0 or lim is None or lim <= 0:
        return {"ok": False, "new_layer_allowed": False, "reason": "jump:veri_yok",
                "live_allowed": False}
    change = abs(b - a) / a * 100.0
    blocked = bool(change >= lim)
    return {
        "ok": True, "change_pct": round(change, 6),
        "new_layer_allowed": not blocked,
        "reason": "jump:%20_esik" if blocked else "",
        "live_allowed": False,
    }


# G3 --------------------------------------------------------------------------
def coverage_report(modules: Any, covered: Any) -> dict[str, Any]:
    mods = set(modules or []) if isinstance(modules, (list, tuple, set)) else set()
    cov = set(covered or []) if isinstance(covered, (list, tuple, set)) else set()
    missing = sorted(mods - cov)
    pct = round(100.0 * len(mods & cov) / len(mods), 2) if mods else 0.0
    return {
        "ok": True, "modules": len(mods), "covered": len(mods & cov),
        "coverage_pct": pct, "missing": missing[:30],
        "live_allowed": False,
    }


# G4 --------------------------------------------------------------------------
USER_GUIDE = (
    "DURAKLAT ne demek?\n"
    "Sistem şu an yeni işlem açmıyor. Bu bir hata değil, güvenli durumdur.\n"
    "Neden? Net kâr maliyetleri karşılamıyor veya veri gecikmeli/yok.\n"
    "Ne yapmalısın? Hiçbir şey. Canlı işlem zaten kapalı. Sistem düzelince "
    "kendiliğinden DEVAM'a geçmez; yalnızca yetkili reset ile açılır.\n"
    "Kâr mı? Sadece masraf düşülmüş net kâr gösterilir. Şu an NO-GO."
)


def user_guide() -> dict[str, Any]:
    return {"text": USER_GUIDE, "pages": 1, "live_allowed": False}


# G5 --------------------------------------------------------------------------
def visual_audit(pages: Any, broken_text: Any) -> dict[str, Any]:
    if not isinstance(pages, (list, tuple)) or not pages:
        return {"ok": False, "passed": False, "reason": "gorsel:veri_yok",
                "live_allowed": False}
    bad = set(broken_text or []) if isinstance(broken_text, (list, tuple, set)) else set()
    missing = sorted(str(p.get("name", "?")) for p in pages
                     if not isinstance(p, dict) or not p.get("design_ok"))
    text_issues = sorted(bad & {"bozuk", "nan", "none", "undefined", "traceback"})
    passed = not missing and not text_issues
    return {
        "ok": True, "pages": len(pages), "design_missing": missing,
        "text_issues": text_issues, "passed": passed,
        "reason": "" if passed else "gorsel:tasarim_veya_yazi",
        "live_allowed": False,
    }
