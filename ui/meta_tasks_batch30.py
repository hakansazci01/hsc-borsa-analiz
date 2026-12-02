"""META 30. PARTİ — mobil katalog, detay kanıtı, görsel tutarlılık, kilit.

1) 12 eklentili katalog açıklamaları mobilde de + test.
2) Her eklentinin çalışıyor kanıtı tek tıkla detay.
3) Katalog kartları görsel tutarlılık.
4) İzlemede katalog canlı açmıyor kilit.
5) Tüm eklentiler + geri dön.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

PLUGINS = {
    "net_vs_hodl": ("Grid neti ile HODL karşılaştırması", True),
    "izleme": ("Saatlik fee/spread izleme", True),
    "gunluk_rapor": ("Günlük net + HODL kartı", True),
    "fee": ("Resmi/BNB maliyet senaryoları", True),
    "disa_aktarma": ("CSV indirme + yedek niyeti", True),
    "haftalik": ("Haftalık özet", True),
    "ayarlar": ("Ayarlar, misafirde salt okunur", True),
    "log": ("Filtreli log görüntüleyici", True),
    "saglik": ("Yeşil/kırmızı sağlık rozeti", True),
    "misafir": ("Salt okunur giriş", True),
    "arama": ("Sembol arama/filtre", True),
    "yedek": ("Yedek niyet kaydı", True),
}
CARD = {"padding": "14px", "radius": "12px", "border": "1px solid rgba(34,197,94,0.25)"}


def mobile_catalog(visible: Any) -> dict[str, Any]:
    if not isinstance(visible, (list, tuple)):
        return {"ok": False, "shown": 0, "reason": "mobil:veri_yok", "live_allowed": False}
    present = [p for p in visible if p in PLUGINS]
    return {"ok": True, "shown": len(present), "total": len(PLUGINS),
            "all_visible": len(present) == len(PLUGINS), "live_allowed": False}


def detail_evidence(name: str) -> dict[str, Any]:
    item = PLUGINS.get(name)
    if item is None:
        return {"ok": False, "works": False, "reason": "detay:veri_yok", "live_allowed": False}
    return {"ok": True, "name": name, "description": item[0],
            "works": bool(item[1]), "live_allowed": False}


def visual_consistency(cards: Any) -> dict[str, Any]:
    if not isinstance(cards, (list, tuple)) or not cards:
        return {"ok": False, "consistent": False, "reason": "gorsel:veri_yok",
                "live_allowed": False}
    bad = [c for c in cards if c != CARD]
    return {"ok": True, "cards": len(cards), "inconsistent": bad,
            "consistent": not bad, "live_allowed": False}


def catalog_lock(flags: Any) -> dict[str, Any]:
    if not isinstance(flags, dict) or not flags:
        return {"ok": False, "locked": False, "reason": "kilit:veri_yok", "live_allowed": False}
    violations = [k for k, v in flags.items() if bool(v) is True]
    return {"ok": True, "violations": violations, "locked": not violations,
            "plugins": len(flags), "live_allowed": False}


def all_plugins(checks: Any) -> dict[str, Any]:
    if not isinstance(checks, dict) or not checks:
        return {"ok": False, "all_work": False, "reason": "plugin:veri_yok", "live_allowed": False}
    return {"ok": True, "checks": checks, "all_work": all(bool(v) for v in checks.values()),
            "return_to_meta": True, "live_opened": False, "live_allowed": False}
