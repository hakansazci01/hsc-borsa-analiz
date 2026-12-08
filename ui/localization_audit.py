"""DİL / YERELLEŞTİRME — Türkçe/İngilizce kritik terim tutarlılığı.

Meta ::HATIRLAT41: sistem iki dilde; terim kayarsa kullanıcı NO-GO'yu yanlış
okur. Kritik terimlerin çeviri sözlüğü ve tutarlılık denetimi.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

TERMS: dict[str, dict[str, str]] = {
    "no_go": {"tr": "NO-GO", "en": "NO-GO", "note": "aynı kalır, çevrilmez"},
    "live_closed": {"tr": "CANLI İŞLEM KAPALI", "en": "LIVE TRADING DISABLED"},
    "paper_only": {"tr": "SADECE KAGIT", "en": "PAPER ONLY"},
    "net_after_cost": {"tr": "MALİYET SONRASI NET", "en": "NET AFTER COST"},
    "edge": {"tr": "EDGE (AVANTAJ)", "en": "EDGE"},
    "cost": {"tr": "MALİYET", "en": "COST"},
    "risk": {"tr": "RİSK", "en": "RISK"},
    "device_mobile": {"tr": "MOBİL", "en": "MOBILE"},
    "device_desktop": {"tr": "MASAÜSTÜ", "en": "DESKTOP"},
    "fee": {"tr": "KOMİSYON", "en": "FEE"},
    "slippage": {"tr": "KAYMA", "en": "SLIPPAGE"},
}


def term(key: str, lang: str = "tr") -> dict[str, Any]:
    t = TERMS.get(str(key))
    if t is None:
        return {"ok": False, "reason": "terim:yok", "live_allowed": False}
    lang_code = str(lang)
    if lang_code not in ("tr", "en"):
        return {"ok": False, "reason": "terim:dil_yok", "live_allowed": False}
    return {"ok": True, "key": key, "lang": lang_code, "value": t[lang_code], "live_allowed": False}


def check_consistency(overrides: Any = None) -> dict[str, Any]:
    """Eksik çeviri veya aynı terimin farklı yazımı var mı?"""
    data = {k: dict(v) for k, v in TERMS.items()}
    if isinstance(overrides, dict):
        for key, value in overrides.items():
            if key in data and isinstance(value, dict):
                data[key].update(value)
    problems = []
    for key, vals in data.items():
        for lang in ("tr", "en"):
            if not str(vals.get(lang, "")).strip():
                problems.append(f"{key}.{lang}: eksik")
    # aynı çeviri farklı anahtarlarda kullanılmış olabilir (karışıklık)
    seen = {}
    for key, vals in data.items():
        for lang in ("tr", "en"):
            v = str(vals.get(lang, "")).strip().lower()
            if not v or v == "no-go":
                continue
            if v in seen and seen[v] != key:
                problems.append(f"{key}.{lang}: '{v}' -> {seen[v]} ile aynı")
            seen[v] = key
    return {"ok": True, "terms": len(data), "problems": problems,
            "consistent": not problems, "live_allowed": False}


def audit(overrides: Any = None) -> dict[str, Any]:
    c = check_consistency(overrides)
    return {"ok": True, "go": False, "verdict": "NO-GO" if c["consistent"] else "İNCELENECEK",
            "terms": c["terms"], "problems": c["problems"][:10],
            "reason": ("terim tutarlılığı anlaşılabilirlik içindir; "
                       "NO-GO kavramı iki dilde de aynı kalır"),
            "live_allowed": False}
