"""KİLİTLİ HOLDOUT — Meta GÖREV2 (salt okunur manifest, fail-closed).

Tarama verisi ile test verisi ayrılır; test verisine taramadan önce bakılamaz.
Manifest bir kez kilitlenir, test izni yalnızca eşleşen parmak izi ve
``peeked=False`` durumunda verilir; kullanımdan sonra ``peeked=True`` olur.

HARD RULES: emir YOK, ağ YOK, secret YOK, canlı izin YOK.
Manifest caller tarafından sağlanır; bu modül dosyaya yazmaz.
"""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any


def fingerprint(rows: Any) -> str | None:
    """Veri parmak izi — aynı verinin tekrar kullanımını engeller."""
    if not isinstance(rows, (list, tuple)) or not rows:
        return None
    try:
        payload = json.dumps(list(rows), ensure_ascii=False, sort_keys=True,
                             separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError):
        return None
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def create_manifest(
    *,
    symbol: str, interval: str,
    scan_fp: str, holdout_fp: str,
    scan_rows: int, holdout_rows: int,
) -> dict[str, Any]:
    """Tarama/test verisini ayıran kilitli manifest (yazmaz, döndürür)."""
    if not scan_fp or not holdout_fp or scan_fp == holdout_fp:
        return {"ok": False, "reason": "fingerprint:missing_or_identical"}
    if int(scan_rows) < 1 or int(holdout_rows) < 1:
        return {"ok": False, "reason": "rows:invalid"}
    return {
        "ok": True,
        "symbol": str(symbol), "interval": str(interval),
        "scan_fingerprint": scan_fp, "holdout_fingerprint": holdout_fp,
        "scan_rows": int(scan_rows), "holdout_rows": int(holdout_rows),
        "locked": True, "peeked": False,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "live_allowed": False,
    }


def request_test(manifest: Any, data_fp: Any, *, phase: str = "test") -> dict[str, Any]:
    """Test verisine erişim izni — tarama aşamasında ASLA verilmez."""
    if not isinstance(manifest, dict) or manifest.get("locked") is not True:
        return {"ok": False, "reason": "holdout:not_locked", "live_allowed": False}
    if manifest.get("peeked") is True:
        return {"ok": False, "reason": "holdout:already_used", "live_allowed": False}
    if str(phase).strip().lower() != "test":
        return {"ok": False, "reason": "holdout:scan_phase_no_peek", "live_allowed": False}
    if not isinstance(data_fp, str) or data_fp != manifest.get("holdout_fingerprint"):
        return {"ok": False, "reason": "holdout:fingerprint_mismatch", "live_allowed": False}
    return {"ok": True, "reason": "", "live_allowed": False}


def mark_used(manifest: Any) -> dict[str, Any]:
    """Test bir kez kullanılır; sonrasında aynı veri tekrar açılamaz."""
    if not isinstance(manifest, dict) or manifest.get("locked") is not True:
        return {"ok": False, "reason": "holdout:not_locked"}
    manifest["peeked"] = True
    return {"ok": True, "peeked": True, "live_allowed": False}


def split_indices(n: int, holdout_frac: float = 0.3) -> dict[str, Any]:
    """Zamansal ayırım: önce tarama, sonra test (karıştırılmaz)."""
    try:
        total = int(n)
        frac = float(holdout_frac)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "split:invalid"}
    if total < 10 or not (0.05 <= frac <= 0.5):
        return {"ok": False, "reason": "split:invalid"}
    cut = int(total * (1.0 - frac))
    return {"ok": True, "scan": list(range(cut)), "test": list(range(cut, total)),
            "cut": cut, "live_allowed": False}
