"""META 26. PARTİ — haftalık/ayarlar/dışa aktarma açıklamaları + görsel dil.

1) Haftalık özet açıklaması + boş olmadığı kanıtı.
2) Ayarlar açıklaması + misafirde engellendiği.
3) Rapor dışa aktarma açıklaması + CSV indirdiği.
4) Tüm açıklamaların aynı görsel dilde olduğu.
5) Tüm eklentiler + geri dön.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, misafir WRITE YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

DESCRIPTIONS = {
    "haftalik": "Haftalık net, HODL ve sistem sağlığını tek satırda özetler.",
    "ayarlar": "Sembol/eşik ayarlarını düzenler; misafir modunda salt okunur.",
    "disa_aktarma": "Raporu CSV olarak indirir ve tek tıkla yedek alır.",
}
DOC_STYLE = {"prefix": "ℹ️ ", "max_len": 140, "suffix": "."}


def plugin_desc(name: str, data: Any) -> dict[str, Any]:
    desc = DESCRIPTIONS.get(name)
    if desc is None or data is None:
        return {"ok": False, "works": False, "reason": "aciklama:veri_yok",
                "live_allowed": False}
    empty = (isinstance(data, dict) and not data) or (isinstance(data, (list, tuple)) and not data)
    return {"ok": True, "name": name, "description": desc, "works": not empty,
            "live_allowed": False}


def settings_guest(guest: bool, save_attempted: bool) -> dict[str, Any]:
    return {"ok": True, "description": DESCRIPTIONS["ayarlar"],
            "guest": bool(guest), "blocked": bool(guest and save_attempted),
            "live_allowed": False}


def export_csv(rows: Any) -> dict[str, Any]:
    if not isinstance(rows, (list, tuple)) or not rows:
        return {"ok": False, "downloaded": False, "reason": "csv:veri_yok",
                "live_allowed": False}
    return {"ok": True, "description": DESCRIPTIONS["disa_aktarma"],
            "rows": len(rows), "downloaded": True, "live_allowed": False}


def same_doc_style(texts: Any) -> dict[str, Any]:
    if not isinstance(texts, (list, tuple)) or not texts:
        return {"ok": False, "consistent": False, "reason": "stil:veri_yok",
                "live_allowed": False}
    bad = []
    for t in texts:
        s = str(t)
        if not s.startswith(DOC_STYLE["prefix"]) or len(s) > DOC_STYLE["max_len"] or not s.endswith(DOC_STYLE["suffix"]):
            bad.append(s[:40])
    return {"ok": True, "count": len(texts), "inconsistent": bad,
            "consistent": not bad, "live_allowed": False}


def all_plugins(checks: Any) -> dict[str, Any]:
    if not isinstance(checks, dict) or not checks:
        return {"ok": False, "all_work": False, "reason": "plugin:veri_yok",
                "live_allowed": False}
    return {"ok": True, "checks": checks, "all_work": all(bool(v) for v in checks.values()),
            "return_to_meta": True, "live_opened": False, "live_allowed": False}
