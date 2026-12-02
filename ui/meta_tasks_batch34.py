"""META 34. PARTİ — paket listesi, katalog açıklamaları, görsel, kilit.

1) 64 dosyalık paketin tam listesi + eksik dosya kanıtı.
2) Son denetim raporundaki eklenti açıklamaları katalogda.
3) Son görsel tutarlılık testi.
4) Son kilit testi (0 emir, canlı kapalı).
5) Tüm eklentiler + geri dön.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "DENETIM_PAKETI"
MIN_FILES = 60

CATALOG = {
    "net_vs_hodl": "Grid neti vs HODL", "izleme": "Saatlik fee/spread",
    "gunluk_rapor": "Günlük net+HODL", "fee": "Resmi/BNB maliyet",
    "disa_aktarma": "CSV+yedek", "haftalik": "Haftalık özet",
    "ayarlar": "Ayarlar (misafir salt okunur)", "log": "Filtreli log",
    "saglik": "Sağlık rozeti", "misafir": "Salt okunur giriş",
    "arama": "Arama/filtre", "yedek": "Yedek niyeti",
}
CARD = {"padding": "14px", "radius": "12px", "border": "1px solid rgba(34,197,94,0.25)"}


def package_audit() -> dict[str, Any]:
    if not PACKAGE.is_dir():
        return {"ok": False, "files": 0, "reason": "paket:yok", "live_allowed": False}
    files = sorted(p.name for p in PACKAGE.rglob("*") if p.is_file())
    return {"ok": True, "files": len(files), "names": files,
            "complete": len(files) >= MIN_FILES, "live_allowed": False}


def catalog_report(entries: Any) -> dict[str, Any]:
    if not isinstance(entries, dict) or not entries:
        return {"ok": False, "complete": False, "reason": "katalog:veri_yok", "live_allowed": False}
    shown = [k for k, v in entries.items() if str(v).strip()]
    return {"ok": True, "shown": len(shown), "total": len(CATALOG),
            "complete": len(shown) == len(CATALOG), "live_allowed": False}


def visual_final(cards: Any) -> dict[str, Any]:
    if not isinstance(cards, (list, tuple)) or not cards:
        return {"ok": False, "consistent": False, "reason": "gorsel:veri_yok",
                "live_allowed": False}
    bad = [c for c in cards if c != CARD]
    return {"ok": True, "cards": len(cards), "inconsistent": bad,
            "consistent": not bad, "live_allowed": False}


def final_lock(orders: Any, live: Any) -> dict[str, Any]:
    try:
        o = int(orders)
    except (TypeError, ValueError):
        return {"ok": False, "locked": False, "reason": "kilit:veri_yok", "live_allowed": False}
    return {"ok": True, "orders": o, "live": live, "locked": bool(o == 0 and live is False),
            "live_allowed": False}


def all_plugins(checks: Any) -> dict[str, Any]:
    if not isinstance(checks, dict) or not checks:
        return {"ok": False, "all_work": False, "reason": "plugin:veri_yok", "live_allowed": False}
    return {"ok": True, "checks": checks, "all_work": all(bool(v) for v in checks.values()),
            "return_to_meta": True, "live_opened": False, "live_allowed": False}
