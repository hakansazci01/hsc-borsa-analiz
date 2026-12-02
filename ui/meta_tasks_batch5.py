"""META 5. PARTİ — dürüstlük ve hız (salt okunur, fail-closed).

1) Walk-forward: tarama verisine bakılmadan OOS testi kanıtı.
2) PBO yüksekse otomatik NO-GO.
3) API anahtarı log/kod sızıntısı taraması.
4) Karar→emir gecikme ölçümü.
5) Ana ekran <1 sn ve kırık link yok kanıtı.

HARD RULES: emir YOK, ağ YOK, yazma YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
import re
from typing import Any


def _finite(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


# G1 --------------------------------------------------------------------------
def walk_forward_proof(folds: Any, peeked_during_scan: bool = False) -> dict[str, Any]:
    if not isinstance(folds, (list, tuple)) or len(folds) < 2:
        return {"ok": False, "oos_before_scan": False, "reason": "wf:fold_yok",
                "live_allowed": False}
    non_overlap = all(
        isinstance(f, dict) and f.get("non_overlap") is True for f in folds
    )
    clean = bool(non_overlap and not peeked_during_scan)
    return {
        "ok": True, "folds": len(folds),
        "non_overlap": bool(non_overlap),
        "peeked_during_scan": bool(peeked_during_scan),
        "oos_before_scan": clean,
        "reason": "" if clean else "wf:veri_sizintisi_oraklama",
        "live_allowed": False,
    }


# G2 --------------------------------------------------------------------------
def pbo_gate(pbo: Any, threshold: float = 0.10) -> dict[str, Any]:
    value, lim = _finite(pbo), _finite(threshold)
    if value is None or lim is None or lim < 0:
        return {"ok": False, "verdict": "NO-GO", "reason": "pbo:veri_yok",
                "live_allowed": False}
    fail = bool(value >= lim)
    return {
        "ok": True, "pbo": value, "max_pbo": lim,
        "verdict": "NO-GO" if fail else "GO-ADAYI",
        "reason": "pbo>=0.10" if fail else "",
        "live_allowed": False,
    }


# G3 --------------------------------------------------------------------------
_SECRET = re.compile(
    r"(api[_-]?key|secret[_-]?key|passphrase|private[_-]?key)\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{12,}",
    re.IGNORECASE,
)


def secret_scan(texts: Any) -> dict[str, Any]:
    if not isinstance(texts, (list, tuple)):
        return {"ok": False, "leaks": 0, "reason": "secret:girdi_yok", "live_allowed": False}
    leaks = []
    for item in texts:
        if isinstance(item, str) and _SECRET.search(item):
            leaks.append(_SECRET.search(item).group(0)[:40])
    return {
        "ok": True, "scanned": len(texts), "leaks": len(leaks),
        "samples": leaks[:3],
        "reason": "secret:logda_anahtar" if leaks else "",
        "live_allowed": False,
    }


# G4 --------------------------------------------------------------------------
def decision_latency(decision_ts: Any, order_ts: Any, max_ms: float = 2000.0) -> dict[str, Any]:
    d, o, lim = _finite(decision_ts), _finite(order_ts), _finite(max_ms)
    if d is None or o is None or o < d or lim is None or lim < 0:
        return {"ok": False, "latency_ms": None, "reason": "latency:veri_yok",
                "live_allowed": False}
    ms = round((o - d) * 1000.0, 4)
    over = bool(ms > lim)
    return {
        "ok": True, "latency_ms": ms, "max_ms": lim,
        "breached": over, "reason": "latency:esik_asildi" if over else "",
        "live_allowed": False,
    }


# G5 --------------------------------------------------------------------------
def screen_perf(open_ms: Any, broken_links: Any) -> dict[str, Any]:
    ms, broken = _finite(open_ms), _finite(broken_links)
    if ms is None or broken is None or ms < 0 or broken < 0:
        return {"ok": False, "passed": False, "reason": "perf:veri_yok",
                "live_allowed": False}
    passed = bool(ms < 1000.0 and broken == 0)
    return {
        "ok": True, "open_ms": ms, "broken_links": int(broken),
        "passed": passed,
        "reason": "" if passed else "perf:1sn_veya_kirik_link",
        "live_allowed": False,
    }
