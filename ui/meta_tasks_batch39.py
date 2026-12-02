"""META 39. PARTİ — dosya/katalog/görsel/günlük izleme açıklamaları (güncelleme).

1) Dosya listesi açıklaması güncelle + eksiksizlik kanıtı.
2) Katalog açıklaması güncelle + her eklentinin kanıtı.
3) Görsel tutarlılık açıklaması güncelle + tüm sayfalarda aynı dil.
4) Günlük izleme açıklaması güncelle + günlük log yazımı.
5) Tüm eklentiler + geri dön.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

DESCRIPTIONS = {
    "dosya": "Paket dosyalarını listeler, eksik olup olmadığını doğrular.",
    "katalog": "12 eklentinin açıklamasını ve çalışıyor kanıtını toplar.",
    "gorsel": "Tüm sayfalarda aynı tasarım dilini doğrular.",
    "izleme": "Günlük 0 emir ve canlı kapalı logunu yazar.",
}
REQUIRED_FILES = {"config.yaml", "streamlit_app.py", "README.md", "DENETIM_PAKETI.zip"}
PAGES = 27


def file_desc(names: Any) -> dict[str, Any]:
    if not isinstance(names, (list, tuple)) or not names:
        return {"ok": False, "complete": False, "reason": "dosya:veri_yok", "live_allowed": False}
    missing = [f for f in REQUIRED_FILES if f not in names]
    return {"ok": True, "description": DESCRIPTIONS["dosya"], "files": len(names),
            "missing": missing, "complete": not missing, "live_allowed": False}


def catalog_desc(entries: Any) -> dict[str, Any]:
    if not isinstance(entries, dict) or not entries:
        return {"ok": False, "all_proven": False, "reason": "katalog:veri_yok", "live_allowed": False}
    proven = [k for k, v in entries.items() if isinstance(v, dict) and bool(v.get("works"))]
    return {"ok": True, "description": DESCRIPTIONS["katalog"], "plugins": len(entries),
            "proven": len(proven), "all_proven": len(proven) == len(entries),
            "live_allowed": False}


def visual_desc(pages: Any, style: Any) -> dict[str, Any]:
    if not isinstance(pages, (list, tuple)) or len(pages) < PAGES:
        return {"ok": False, "consistent": False, "reason": "gorsel:sayfa_yok",
                "live_allowed": False}
    bad = [p for p in pages if p != style]
    return {"ok": True, "description": DESCRIPTIONS["gorsel"], "pages": len(pages),
            "inconsistent": bad, "consistent": not bad, "live_allowed": False}


def daily_desc(logs: Any) -> dict[str, Any]:
    if not isinstance(logs, (list, tuple)) or not logs:
        return {"ok": False, "logged": False, "reason": "izleme:veri_yok", "live_allowed": False}
    ok = all(isinstance(x, dict) and x.get("orders") == 0 and x.get("live") is False for x in logs)
    return {"ok": True, "description": DESCRIPTIONS["izleme"], "days": len(logs),
            "logged": ok, "live_allowed": False}


def all_plugins(checks: Any) -> dict[str, Any]:
    if not isinstance(checks, dict) or not checks:
        return {"ok": False, "all_work": False, "reason": "plugin:veri_yok", "live_allowed": False}
    return {"ok": True, "checks": checks, "all_work": all(bool(v) for v in checks.values()),
            "return_to_meta": True, "live_opened": False, "live_allowed": False}
