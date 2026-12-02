"""META 25. PARTİ — izleme/sağlık/log açıklamaları + görsel tutarlılık.

1) İzleme eklentisi açıklaması + boş olmadığı kanıtı.
2) Sağlık rozeti açıklaması + doğru rozet.
3) Log görüntüleyici açıklaması + doğru log.
4) Tüm eklenti kartları görsel tutarlılık.
5) Tüm eklentiler açıklama + çalışıyor kanıtı + geri dön.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

DESCRIPTIONS = {
    "izleme": "Saatlik fee/spread ölçer, emir sayısını kaydeder, canlı açmaz.",
    "saglik": "Süreç/uygulama/kapı sağlığını yeşil-kırmızı rozetle gösterir.",
    "log": "Son log satırlarını filtreleyerek gösterir.",
}

CARD_STYLE = {"padding": "14px", "radius": "12px", "border": "1px solid rgba(34,197,94,0.25)"}


def plugin_info(name: str, data: Any) -> dict[str, Any]:
    desc = DESCRIPTIONS.get(name)
    if desc is None or data is None:
        return {"ok": False, "works": False, "reason": "plugin:veri_yok",
                "live_allowed": False}
    empty = (isinstance(data, dict) and not data) or (isinstance(data, (list, tuple)) and not data)
    return {"ok": True, "name": name, "description": desc,
            "works": not empty, "live_allowed": False}


def health_badge_ok(processes: Any, app: Any, gate: Any) -> dict[str, Any]:
    ok = bool(isinstance(processes, int) and processes >= 4 and app and gate)
    return {"ok": True, "badge": "YESIL" if ok else "KIRMIZI",
            "description": DESCRIPTIONS["saglik"], "correct": ok,
            "live_allowed": False}


def log_viewer_ok(lines: Any) -> dict[str, Any]:
    if not isinstance(lines, (list, tuple)) or not lines:
        return {"ok": False, "works": False, "reason": "log:veri_yok",
                "live_allowed": False}
    return {"ok": True, "lines": len(lines), "description": DESCRIPTIONS["log"],
            "works": True, "live_allowed": False}


def visual_consistency(cards: Any) -> dict[str, Any]:
    if not isinstance(cards, (list, tuple)) or not cards:
        return {"ok": False, "consistent": False, "reason": "gorsel:veri_yok",
                "live_allowed": False}
    bad = [c for c in cards if c != CARD_STYLE]
    return {"ok": True, "cards": len(cards), "style": CARD_STYLE,
            "inconsistent": bad, "consistent": not bad, "live_allowed": False}


def all_plugins(checks: Any) -> dict[str, Any]:
    if not isinstance(checks, dict) or not checks:
        return {"ok": False, "all_work": False, "reason": "plugin:veri_yok",
                "live_allowed": False}
    return {"ok": True, "checks": checks, "all_work": all(bool(v) for v in checks.values()),
            "return_to_meta": True, "live_opened": False, "live_allowed": False}
