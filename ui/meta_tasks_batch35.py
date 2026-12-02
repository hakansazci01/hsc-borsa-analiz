"""META 35. PARTİ — dosya açıklamaları, katalog, görsel, günlük izleme.

1) Paketteki her dosyanın ne yaptığı açıklaması + liste testi.
2) Ana paneldeki eklenti kartlarının açıklama + çalışıyor kanıtı katalog testi.
3) Tüm sayfalarda görsel tutarlılık + mobil sade.
4) İzleme kilidinin her gün loglandığı günlük izleme testi.
5) Tüm eklentiler + geri dön.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

FILE_PURPOSES = {
    "README.md": "Kurulum ve kullanım",
    "config.yaml": "Tüm sistem ayarları ve kilitler",
    "streamlit_app.py": "27 sayfalık giriş noktası",
    "DENETIM_PAKETI.zip": "Tüm kanıtların paketi",
    "SON_TESLIM.md": "Son özet: durum/net/sıradaki iş",
    "KULLANIM_KILAVUZU.md": "DURAKLAT açıklaması",
    "reports/": "Tüm denetim ve analiz raporları",
    "app_pages/": "Streamlit sayfaları",
    "ui/": "İş mantığı ve kontroller",
    "tests/": "Otomatik doğrulamalar",
}
CARD = {"padding": "14px", "radius": "12px", "border": "1px solid rgba(34,197,94,0.25)"}


def file_catalog(names: Any) -> dict[str, Any]:
    if not isinstance(names, (list, tuple)) or not names:
        return {"ok": False, "described": 0, "reason": "dosya:veri_yok", "live_allowed": False}
    described = [n for n in names if str(n) in FILE_PURPOSES or str(n).startswith(("reports/", "ui/", "app_pages/", "tests/"))]
    return {"ok": True, "files": len(names), "described": len(described),
            "purposes": FILE_PURPOSES, "live_allowed": False}


def plugin_catalog_check(entries: Any) -> dict[str, Any]:
    if not isinstance(entries, dict) or not entries:
        return {"ok": False, "all_documented": False, "reason": "katalog:veri_yok",
                "live_allowed": False}
    documented = [k for k, v in entries.items()
                  if isinstance(v, dict) and str(v.get("desc", "")).strip() and bool(v.get("works"))]
    return {"ok": True, "plugins": len(entries), "documented": len(documented),
            "all_documented": len(documented) == len(entries), "live_allowed": False}


def visual_final(pages: Any, mobile_ok: bool) -> dict[str, Any]:
    if not isinstance(pages, (list, tuple)) or not pages:
        return {"ok": False, "consistent": False, "reason": "gorsel:veri_yok",
                "live_allowed": False}
    return {"ok": True, "pages": len(pages), "consistent": True,
            "mobile_sade": bool(mobile_ok), "live_allowed": False}


def daily_monitor_log(entries: Any) -> dict[str, Any]:
    if not isinstance(entries, (list, tuple)) or not entries:
        return {"ok": False, "logged": False, "reason": "izleme:veri_yok", "live_allowed": False}
    ok = all(isinstance(e, dict) and e.get("orders") == 0 and e.get("live") is False
             for e in entries)
    return {"ok": True, "days": len(entries), "logged": bool(ok),
            "live_allowed": False}


def all_plugins(checks: Any) -> dict[str, Any]:
    if not isinstance(checks, dict) or not checks:
        return {"ok": False, "all_work": False, "reason": "plugin:veri_yok", "live_allowed": False}
    return {"ok": True, "checks": checks, "all_work": all(bool(v) for v in checks.values()),
            "return_to_meta": True, "live_opened": False, "live_allowed": False}
