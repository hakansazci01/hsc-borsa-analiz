"""META 37. PARTİ — dosya listesi/katalog/görsel/günlük izleme açıklamaları.

1) Dosya listesi eklentisi açıklaması + doğruluğu.
2) Katalog eklentisi açıklaması + her eklentinin kanıtı.
3) Görsel tutarlılık açıklaması + tüm sayfalarda aynı dil.
4) Günlük izleme açıklaması + günlük log yazımı.
5) Tüm eklentiler + geri dön.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

DESCRIPTIONS = {
    "dosya_listesi": "Paketteki dosyaları ve amaçlarını listeler, eksik olup olmadığını kontrol eder.",
    "katalog": "Tüm eklentilerin ne yaptığını ve çalışıyor kanıtını tek yerde toplar.",
    "gorsel": "Tüm sayfalarda aynı renk/yazı tipi/düzeni doğrular.",
    "gunluk_izleme": "Her gün 0 emir ve canlı kapalı durumunu loglar.",
}
EXPECTED_FILES = {"config.yaml", "streamlit_app.py", "README.md", "DENETIM_PAKETI.zip"}


def file_list_plugin(names: Any) -> dict[str, Any]:
    if not isinstance(names, (list, tuple)) or not names:
        return {"ok": False, "correct": False, "reason": "dosya:veri_yok", "live_allowed": False}
    missing = [f for f in EXPECTED_FILES if f not in names]
    return {"ok": True, "description": DESCRIPTIONS["dosya_listesi"],
            "files": len(names), "missing": missing, "correct": not missing,
            "live_allowed": False}


def catalog_plugin(entries: Any) -> dict[str, Any]:
    if not isinstance(entries, dict) or not entries:
        return {"ok": False, "all_proven": False, "reason": "katalog:veri_yok", "live_allowed": False}
    proven = [k for k, v in entries.items() if isinstance(v, dict) and bool(v.get("works"))]
    return {"ok": True, "description": DESCRIPTIONS["katalog"],
            "plugins": len(entries), "proven": len(proven),
            "all_proven": len(proven) == len(entries), "live_allowed": False}


def visual_plugin(pages: Any, style: Any) -> dict[str, Any]:
    if not isinstance(pages, (list, tuple)) or not pages:
        return {"ok": False, "consistent": False, "reason": "gorsel:veri_yok", "live_allowed": False}
    bad = [p for p in pages if p != style]
    return {"ok": True, "description": DESCRIPTIONS["gorsel"],
            "pages": len(pages), "inconsistent": bad, "consistent": not bad,
            "live_allowed": False}


def daily_monitor_plugin(logs: Any) -> dict[str, Any]:
    if not isinstance(logs, (list, tuple)) or not logs:
        return {"ok": False, "logged": False, "reason": "izleme:veri_yok", "live_allowed": False}
    ok = all(isinstance(x, dict) and x.get("orders") == 0 and x.get("live") is False for x in logs)
    return {"ok": True, "description": DESCRIPTIONS["gunluk_izleme"],
            "days": len(logs), "logged": ok, "live_allowed": False}


def all_plugins(checks: Any) -> dict[str, Any]:
    if not isinstance(checks, dict) or not checks:
        return {"ok": False, "all_work": False, "reason": "plugin:veri_yok", "live_allowed": False}
    return {"ok": True, "checks": checks, "all_work": all(bool(v) for v in checks.values()),
            "return_to_meta": True, "live_opened": False, "live_allowed": False}
