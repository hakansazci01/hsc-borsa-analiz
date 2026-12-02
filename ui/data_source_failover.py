# -*- coding: utf-8 -*-
"""VERİ KAYNAĞI YEDEĞİ — birincil kaynak çökerse son bilinen iyi veri.

Meta ::HATIRLAT49: sistem tek ücretsiz kaynağa dayanıyor; kaynak çökerse 57
kontrol durur. Gerçek ikinci bir API olmadığı için yedek = diskdeki son
başarılı anlık görüntü (snapshot), bayatlık uyarısıyla birlikte.

HARD RULES: emir YOK, ağ YOK (mevcut veri katmanı), canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from ui import auth

SNAPSHOT_DIR = Path(auth.USERS_DIR) / "candle_snapshots"
MAX_AGE_SEC = 3600.0


def _snapshot_path(symbol: str, interval: str) -> Path:
    safe = "".join(c for c in f"{symbol}_{interval}" if c.isalnum() or c in "_-")
    return SNAPSHOT_DIR / f"{safe}.csv"


def save_snapshot(frame: Any, symbol: str, interval: str) -> dict[str, Any]:
    """Başarılı veriyi diske son iyi kopya olarak yaz."""
    if frame is None or getattr(frame, "empty", True):
        return {"ok": False, "reason": "snapshot:veri_yok", "live_allowed": False}
    p = _snapshot_path(symbol, interval)
    p.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(p, index=False)
    return {"ok": True, "path": str(p), "rows": len(frame),
            "live_allowed": False}


def load_snapshot(symbol: str, interval: str) -> dict[str, Any]:
    p = _snapshot_path(symbol, interval)
    if not p.exists():
        return {"ok": False, "reason": "snapshot:yok", "live_allowed": False}
    try:
        import pandas as pd
        frame = pd.read_csv(p)
    except (OSError, ValueError):
        return {"ok": False, "reason": "snapshot:bozuk", "live_allowed": False}
    age = time.time() - p.stat().st_mtime
    return {"ok": True, "frame": frame, "age_sec": round(age, 1),
            "stale": age > MAX_AGE_SEC,
            "source": "disk_snapshot", "live_allowed": False}


def fetch_with_failover(symbol: str, interval: str, limit: int,
                        primary: Any = None) -> dict[str, Any]:
    """Önce birincil kaynak, yoksa disk snapshot (bayat uyarılı)."""
    from ui import tr_candles
    fn = primary if callable(primary) else tr_candles.fetch
    frame = fn(symbol, interval, limit)
    if frame is not None and not getattr(frame, "empty", True):
        save_snapshot(frame, symbol, interval)
        return {"ok": True, "frame": frame, "source": "primary",
                "stale": False, "live_allowed": False}
    snap = load_snapshot(symbol, interval)
    if not snap["ok"]:
        return {"ok": False, "reason": "hicbir_kaynak_yok", "live_allowed": False}
    return {"ok": True, "frame": snap["frame"], "source": "disk_snapshot",
            "stale": snap["stale"], "age_sec": snap["age_sec"],
            "live_allowed": False}


def audit(symbol: str = "BTC_TRY", interval: str = "4h") -> dict[str, Any]:
    s = load_snapshot(symbol, interval)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "backup_exists": s["ok"], "stale": s.get("stale") if s["ok"] else None,
            "reason": ("yedek kaynak yalnızca son bilinen iyi veridir; "
                       "bayat veriyle yeni karar verilmez, NO-GO korunur"),
            "live_allowed": False}
