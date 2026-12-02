"""META 28. PARTİ — eklenti kataloğu, çalışıyor kanıtı, görsel tutarlılık, kilit.

1) Tüm eklentilerin açıklamasını tek sayfada toplayan katalog.
2) Katalogdaki her eklentinin çalışıyor kanıtı.
3) Ana panel kartlarının görsel tutarlılığı (son görsel test).
4) İzleme modunda tüm eklentilerin canlı kapalı olduğu kilit testi.
5) Tüm eklentiler + geri dön.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

CATALOG = {
    "net_vs_hodl": "Grid neti ile HODL'u karşılaştırır.",
    "izleme": "Saatlik fee/spread ve emir sayısını izler.",
    "gunluk_rapor": "Günlük net ve HODL kartı.",
    "fee": "Resmi/BNB maliyet senaryoları.",
    "disa_aktarma": "CSV indirme ve yedek niyeti.",
    "haftalik": "Haftalık özet kartı.",
    "ayarlar": "Ayarlar; misafirde salt okunur.",
    "log": "Filtreli log görüntüleyici.",
    "saglik": "Yeşil/kırmızı sağlık rozeti.",
    "misafir": "Salt okunur giriş.",
    "arama": "Sembol arama/filtre.",
    "yedek": "Yedek niyet kaydı.",
}
CARD_STYLE = {"padding": "14px", "radius": "12px", "border": "1px solid rgba(34,197,94,0.25)"}


def catalog() -> dict[str, Any]:
    return {"ok": True, "entries": CATALOG, "count": len(CATALOG), "live_allowed": False}


def catalog_works(results: Any) -> dict[str, Any]:
    if not isinstance(results, dict) or not results:
        return {"ok": False, "all_work": False, "reason": "katalog:veri_yok",
                "live_allowed": False}
    missing = [k for k in CATALOG if k not in results]
    all_ok = bool(not missing and all(bool(v) for v in results.values()))
    return {"ok": True, "checked": len(results), "missing": missing,
            "all_work": all_ok, "live_allowed": False}


def visual_consistency(cards: Any) -> dict[str, Any]:
    if not isinstance(cards, (list, tuple)) or not cards:
        return {"ok": False, "consistent": False, "reason": "gorsel:veri_yok",
                "live_allowed": False}
    bad = [c for c in cards if c != CARD_STYLE]
    return {"ok": True, "cards": len(cards), "style": CARD_STYLE,
            "inconsistent": bad, "consistent": not bad, "live_allowed": False}


def locked_in_monitoring(flags: Any) -> dict[str, Any]:
    if not isinstance(flags, dict) or not flags:
        return {"ok": False, "locked": False, "reason": "kilit:veri_yok",
                "live_allowed": False}
    violations = [k for k, v in flags.items() if bool(v) is True]
    return {"ok": True, "plugins": len(flags), "violations": violations,
            "locked": not violations, "live_allowed": False}


def all_plugins(checks: Any) -> dict[str, Any]:
    if not isinstance(checks, dict) or not checks:
        return {"ok": False, "all_work": False, "reason": "plugin:veri_yok",
                "live_allowed": False}
    return {"ok": True, "checks": checks, "all_work": all(bool(v) for v in checks.values()),
            "return_to_meta": True, "live_opened": False, "live_allowed": False}
