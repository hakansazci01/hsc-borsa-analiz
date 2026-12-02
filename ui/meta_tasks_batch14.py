"""META 14. PARTİ — GO koşulları, izleme, temizlik, yedek, teslim (salt okunur).

1) GO olma koşulları listesi + tek tek test.
2) Fee/spread koşullara inerse otomatik uyarı (koşul izleme).
3) Kodda TODO/geçici yazı taraması + temizlik kanıtı.
4) Kararlı sürüm yedeği + geri yükleme testi.
5) Tek sayfalık son teslim özeti: durum, net, sıradaki iş.

HARD RULES: emir YOK, ağ YOK, yazma YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any

GO_CONDITIONS = {
    "net_positive": 0.0,
    "min_trades": 30,
    "dsr_min": 0.95,
    "pbo_max": 0.10,
    "beats_hodl": True,
    "walk_forward": True,
    "preregistered": True,
}


def _finite(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def go_gate(
    net_pct: Any, trades: Any, dsr: Any, pbo: Any,
    beats_hodl: bool, walk_forward: bool, preregistered: bool
) -> dict[str, Any]:
    n, t, d, p = _finite(net_pct), _finite(trades), _finite(dsr), _finite(pbo)
    if None in (n, t, d, p):
        return {"ok": False, "go": False, "reason": "go:veri_yok", "live_allowed": False}
    failed = []
    if n <= GO_CONDITIONS["net_positive"]:
        failed.append("net<=0")
    if t < GO_CONDITIONS["min_trades"]:
        failed.append("trades<30")
    if d < GO_CONDITIONS["dsr_min"]:
        failed.append("dsr<0.95")
    if p >= GO_CONDITIONS["pbo_max"]:
        failed.append("pbo>=0.10")
    if not beats_hodl:
        failed.append("HODL_yenilemedi")
    if not walk_forward:
        failed.append("WF_yok")
    if not preregistered:
        failed.append("on_kayit_yok")
    return {"ok": True, "go": not failed, "failed": failed,
            "conditions": GO_CONDITIONS, "live_allowed": False}


def condition_monitor(current_fee_pct: Any, current_spread_pct: Any,
                      fee_target: float = 0.10, spread_target: float = 0.10) -> dict[str, Any]:
    fee, spread = _finite(current_fee_pct), _finite(current_spread_pct)
    if fee is None or spread is None or fee < 0 or spread < 0:
        return {"ok": False, "alert": True, "reason": "monitor:veri_yok",
                "live_allowed": False}
    improved = bool(fee <= fee_target or spread <= spread_target)
    return {"ok": True, "fee_pct": fee, "spread_pct": spread,
            "targets": {"fee_pct": fee_target, "spread_pct": spread_target},
            "improved": improved,
            "reason": "monitor:kosul_iyilesdi" if improved else "",
            "live_allowed": False}


TODO_SCAN = ("TODO", "FIXME", "XXX", "HACK", "gecici", "geçici", "PLACEHOLDER")


def todo_scan(sources: Any) -> dict[str, Any]:
    if not isinstance(sources, (list, tuple)):
        return {"ok": False, "found": 0, "reason": "todo:veri_yok", "live_allowed": False}
    hits = []
    for src in sources:
        if not isinstance(src, str):
            continue
        for tag in TODO_SCAN:
            if tag.lower() in src.lower():
                hits.append(tag)
                break
    return {"ok": True, "scanned": len(sources), "found": len(hits),
            "tags": sorted(set(hits)), "clean": not hits,
            "live_allowed": False}


def stable_backup(files: Any, restored: Any) -> dict[str, Any]:
    if not isinstance(files, (list, tuple)) or not isinstance(restored, (list, tuple)):
        return {"ok": False, "verified": False, "reason": "backup:veri_yok",
                "live_allowed": False}
    verified = bool(set(files) == set(restored) and len(files) > 0)
    return {"ok": True, "files": len(files), "verified": verified,
            "reason": "backup:uyusmuyor" if not verified else "",
            "live_allowed": False}


def final_summary(state: str, net_pct: Any, next_job: str) -> dict[str, Any]:
    n = _finite(net_pct)
    return {"durum": str(state or "DURAKLAT").strip().upper()[:20],
            "net": f"{n:.4f}%" if n is not None else "—",
            "siradaki_is": str(next_job or "Yeni görev bekleniyor")[:200],
            "fields": 3, "live_allowed": False}
