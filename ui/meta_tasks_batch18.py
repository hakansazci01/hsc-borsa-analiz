"""META 18. PARTİ — güvenlik, tasarım, rapor kartı, canlı veri, uçtan uca.

1) Misafir modunda yazma engeli — tüm sayfalarda güvenlik testi verisi.
2) Tutarlı tasarım dili (renk/yazı tipi) kanıtı.
3) Günlük rapor kartı verisi.
4) Saatlik grafik güncelleme kanıtı (canlı veri testi).
5) Uçtan uca akış: giriş → ana panel → eklentiler → izleme.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, misafir WRITE YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any

WRITE_PAGES = ("ayarlar", "hesabim", "bot", "canli")
DESIGN_TOKENS = {"color": "#22c55e", "font": "Inter",
                 "surface": "rgba(255,255,255,0.04)", "radius": "12px"}


def _finite(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def guest_write_guard(pages: Any, read_only: bool = True) -> dict[str, Any]:
    if not isinstance(pages, (list, tuple)):
        return {"ok": False, "blocked": 0, "reason": "guest:veri_yok",
                "live_allowed": False}
    blocked = sum(1 for p in pages if str(p) in WRITE_PAGES) if read_only else 0
    return {"ok": True, "pages": len(pages), "blocked": blocked,
            "read_only": bool(read_only), "secure": bool(blocked > 0 or not read_only),
            "live_allowed": False}


def design_consistency(page_tokens: Any) -> dict[str, Any]:
    if not isinstance(page_tokens, (list, tuple)):
        return {"ok": False, "consistent": False, "reason": "design:veri_yok",
                "live_allowed": False}
    bad = []
    for item in page_tokens:
        if not isinstance(item, dict) or any(
            str(item.get(k, "")) != v for k, v in DESIGN_TOKENS.items()
        ):
            bad.append(str(item.get("name", "?")) if isinstance(item, dict) else "?")
    return {"ok": True, "tokens": DESIGN_TOKENS, "pages": len(page_tokens),
            "inconsistent": bad, "consistent": not bad, "live_allowed": False}


def daily_report_card(net_pct: Any, hodl_pct: Any, reason: Any) -> dict[str, Any]:
    n, h = _finite(net_pct), _finite(hodl_pct)
    if n is None or h is None:
        return {"ok": False, "reason": "card:veri_yok", "live_allowed": False}
    return {"ok": True, "net_pct": n, "hodl_pct": h,
            "duraklatma_nedeni": str(reason or "—")[:120],
            "verdict": "NO-GO" if n <= 0 else "GO-ADAYI", "live_allowed": False}


def hourly_refresh(samples: Any, expected_step_sec: float = 3600.0) -> dict[str, Any]:
    if not isinstance(samples, (list, tuple)) or len(samples) < 2:
        return {"ok": False, "refreshed": False, "reason": "hourly:veri_yok",
                "live_allowed": False}
    times = [_finite(s) for s in samples]
    if any(t is None for t in times):
        return {"ok": False, "refreshed": False, "reason": "hourly:bozuk",
                "live_allowed": False}
    deltas = [times[i + 1] - times[i] for i in range(len(times) - 1)]  # type: ignore[operator]
    ok = all(d <= expected_step_sec + 1 for d in deltas)
    return {"ok": True, "samples": len(samples), "refreshed": ok,
            "max_gap_sec": round(max(deltas), 2) if deltas else 0,
            "live_allowed": False}


def e2e_flow(login_ok: bool, panel_ok: bool, plugins_ok: bool, monitor_ok: bool) -> dict[str, Any]:
    steps = {"giris": login_ok, "ana_panel": panel_ok,
             "eklentiler": plugins_ok, "izleme": monitor_ok}
    return {"ok": True, "steps": steps, "all_ok": all(steps.values()),
            "live_opened": False, "live_allowed": False}
