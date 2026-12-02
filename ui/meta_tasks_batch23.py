"""META 23. PARTİ — ipucu kartı, log filtresi, hata mesajı, sağlık rozeti canlı veri, akış.

1) İpucu kartları görsel iyileştirme + doğrulama.
2) Log görüntüleyiciye görsel filtre.
3) Tüm sayfalarda sade hata mesajları.
4) Sağlık rozetinin saatlik güncellendiği canlı veri testi.
5) Tüm akış + geri dön (durma).

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

TIP_STYLE = {"bg": "rgba(34,197,94,0.08)", "border": "1px solid rgba(34,197,94,0.25)",
             "icon": ":material/lightbulb:"}


def tip_card(text: Any, style: Any = None) -> dict[str, Any]:
    s = str(text or "").strip()
    if not s or len(s) > 200:
        return {"ok": False, "visible": False, "reason": "tip:metin_yok",
                "live_allowed": False}
    st = dict(style or TIP_STYLE)
    return {"ok": True, "visible": True, "text": s, "style": st,
            "styled": all(k in st for k in TIP_STYLE), "live_allowed": False}


def log_filter(lines: Any, needle: str = "") -> dict[str, Any]:
    if not isinstance(lines, (list, tuple)):
        return {"ok": False, "rows": [], "reason": "log:veri_yok", "live_allowed": False}
    q = str(needle or "").strip().lower()
    rows = [str(x) for x in lines if not q or q in str(x).lower()]
    return {"ok": True, "rows": rows, "count": len(rows), "filter": q,
            "live_allowed": False}


def error_message_sane(text: Any) -> dict[str, Any]:
    s = str(text or "").strip()
    bad = ("traceback" in s.lower() or "exception" in s.lower() or len(s) > 160)
    return {"ok": True, "sade": not bad, "text": s[:160],
            "reason": "hata:ham_istisna" if bad else "", "live_allowed": False}


def health_refresh(samples: Any) -> dict[str, Any]:
    if not isinstance(samples, (list, tuple)) or len(samples) < 2:
        return {"ok": False, "refreshed": False, "reason": "health:veri_yok",
                "live_allowed": False}
    states = [str(s) for s in samples]
    changed = any(states[i] != states[i - 1] for i in range(1, len(states)))
    return {"ok": True, "samples": len(states), "refreshed": changed,
            "reason": "health:guncellendi" if changed else "health:sabit",
            "live_allowed": False}


def full_flow_and_return(login: bool, tip: bool, log: bool, health: bool) -> dict[str, Any]:
    steps = {"giris": login, "ipucu": tip, "log": log, "saglik": health}
    return {"ok": True, "steps": steps, "all_ok": all(steps.values()),
            "return_to_meta": True, "live_opened": False, "live_allowed": False}
