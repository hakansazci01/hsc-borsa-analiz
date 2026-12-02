"""META 36. PARTİ — paket audit kataloğu, son katalog/görsel/kilit.

1) Paket audit dosyalarının açıklaması katalogda + test.
2) 12 eklentinin açıklama + kanıtı ana panelde son katalog testi.
3) Son görsel tutarlılık testi.
4) Son kilit testi (0 emir, canlı kapalı).
5) Tüm eklentiler + geri dön.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

FILES = {
    "config.yaml": "Sistem ayarları ve güvenlik kilitleri",
    "streamlit_app.py": "27 sayfalık uygulama girişi",
    "DENETIM_PAKETI.zip": "Tüm kanıtların paketi",
    "reports/": "Denetim ve analiz raporları",
    "ui/": "İş mantığı ve kontroller",
    "tests/": "Otomatik testler",
}
PLUGINS = {
    "net_vs_hodl": "HODL karşılaştırması", "izleme": "Saatlik izleme",
    "gunluk_rapor": "Günlük rapor", "fee": "Maliyet senaryoları",
    "disa_aktarma": "CSV/yedek", "haftalik": "Haftalık özet",
    "ayarlar": "Ayarlar", "log": "Log görüntüleyici",
    "saglik": "Sağlık rozeti", "misafir": "Misafir girişi",
    "arama": "Arama", "yedek": "Yedek niyeti",
}
CARD = {"padding": "14px", "radius": "12px", "border": "1px solid rgba(34,197,94,0.25)"}


def audit_catalog(names: Any) -> dict[str, Any]:
    if not isinstance(names, (list, tuple)) or not names:
        return {"ok": False, "described": 0, "reason": "audit:veri_yok", "live_allowed": False}
    described = [n for n in names if str(n) in FILES]
    return {"ok": True, "files": len(names), "described": len(described),
            "purposes": FILES, "live_allowed": False}


def final_plugin_catalog(entries: Any) -> dict[str, Any]:
    if not isinstance(entries, dict) or not entries:
        return {"ok": False, "all_documented": False, "reason": "katalog:veri_yok",
                "live_allowed": False}
    ok = [k for k, v in entries.items() if isinstance(v, dict) and v.get("desc") and v.get("works")]
    return {"ok": True, "plugins": len(entries), "documented": len(ok),
            "all_documented": len(ok) == len(PLUGINS), "live_allowed": False}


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
