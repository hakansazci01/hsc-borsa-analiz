# -*- coding: utf-8 -*-
"""VERİ BÜTÜNLÜĞÜ — candle sürekliliği, duplicate, timestamp, symbol mapping.

Meta ::ONAY2 ile onaylandı. Kaynak: TradeJS pre-live checklist ("candle
continuity, duplicates, timestamps, symbol mapping are checked").

Bu modül DOĞRULAMA altyapısıdır; veri bozuksa 47 kontrolün tamamı güvenilmez.
HARD RULES: emir YOK, ağ YOK (mevcut tr_candles katmanı), canlı izin YOK.
"""

from __future__ import annotations

import math
from typing import Any

import pandas as pd

from ui import tr_candles

REQUIRED = ("Open", "High", "Low", "Close", "Volume")
INTERVAL_MIN = {"5m": 5, "15m": 15, "1h": 60, "4h": 240, "1d": 1440}


def _finite(v: Any) -> bool:
    try:
        return math.isfinite(float(v))
    except (TypeError, ValueError):
        return False


def analyze(frame: Any, previous: Any = None) -> dict[str, Any]:
    """Metadata kaynak değişimini denetle (risk_cost_stats kontratı).

    Döndürür: level (ok|suspect), source, source_switch, events[].note.
    Salt okunur; emir/para hareketi YOK.
    """
    if frame is None or getattr(frame, "empty", True):
        return {"ok": False, "reason": "butunluk:veri_yok", "live_allowed": False}
    attrs = getattr(frame, "attrs", {}) or {}
    source = str(attrs.get("source", "unknown"))
    history = attrs.get("source_history", [])
    switched = False
    events: list[dict[str, Any]] = []
    if isinstance(history, (list, tuple)) and len(history) > 1:
        names = {str(x) for x in history}
        if len(names) > 1:
            switched = True
            events.append({"note": f"kaynağı değişti: {' -> '.join(str(x) for x in history)}"})
    if isinstance(previous, dict) and previous.get("source") is not None:
        prev = str(previous.get("source"))
        if prev != source:
            switched = True
            events.append({"note": f"kaynağı değişti: {prev} -> {source}"})

    # Fiyat / hacim anomalisi → karantina (test_invariants kontratı)
    bad_data = False
    cols = getattr(frame, "columns", [])
    if "Close" in cols:
        c = pd.to_numeric(frame["Close"], errors="coerce")
        if len(c) > 1 and float(c.dropna().min() or 0) > 0:
            jump = c.pct_change().abs().max()
            if pd.notna(jump) and float(jump) > 0.20:
                bad_data = True
                events.append({"note": "fiyat sıçraması: %s" % round(float(jump), 3)})
    if "Volume" in cols:
        v = pd.to_numeric(frame["Volume"], errors="coerce").dropna()
        med = float(v.median()) if len(v) else 0.0
        if med > 0 and (float(v.min()) < med * 0.1 or float(v.max()) > med * 10):
            bad_data = True
            events.append({"note": "hacim anomalisi"})

    level = "quarantine" if bad_data else ("suspect" if switched else "ok")
    return {"ok": True, "level": level, "source": source,
            "source_switch": switched, "events": events,
            "live_allowed": False}


def check_frame(frame: Any, symbol: str = "BTC_TRY",
                timeframe: str = "4h") -> dict[str, Any]:
    """Tek OHLCV DataFrame'i çok yönlü doğrula."""
    if frame is None or getattr(frame, "empty", True):
        return {"ok": False, "reason": "butunluk:veri_yok", "live_allowed": False}
    cols = [c for c in REQUIRED if c in frame.columns]
    if len(cols) != len(REQUIRED):
        return {"ok": False, "reason": f"butunluk:eksik_kolon:{cols}",
                "live_allowed": False}
    f = frame.copy()
    issues: list[str] = []

    # 1) sayısal / sonlu
    numeric_bad = 0
    for col in REQUIRED:
        vals = pd.to_numeric(f[col], errors="coerce")
        numeric_bad += int((~vals.map(_finite)).sum())
    if numeric_bad:
        issues.append(f"sonlu_olmayan:{numeric_bad}")

    # 2) OHLC mantığı
    o, h, l, c = (pd.to_numeric(f[x], errors="coerce")
                  for x in ("Open", "High", "Low", "Close"))
    ohlc_bad = int(((h < o) | (h < c) | (l > o) | (l > c) | (l <= 0) | (c <= 0)).sum())
    if ohlc_bad:
        issues.append(f"ohlc_hatali:{ohlc_bad}")
    vol_bad = int((pd.to_numeric(f["Volume"], errors="coerce") < 0).sum())
    if vol_bad:
        issues.append(f"negatif_hacim:{vol_bad}")

    # 3) timestamp: duplicate + sıra + boşluk
    dup = 0
    nonmono = 0
    gaps = 0
    ts = None
    if isinstance(f.index, pd.DatetimeIndex):
        ts = f.index
    elif "timestamp" in f.columns or "Date" in f.columns:
        key = "timestamp" if "timestamp" in f.columns else "Date"
        ts = pd.to_datetime(f[key], errors="coerce")
    if ts is not None:
        dup = int(ts.duplicated().sum())
        nonmono = int((ts.to_series().diff().dropna() <= pd.Timedelta(0)).sum())
        expected = INTERVAL_MIN.get(str(timeframe).lower(), 240)
        diffs = ts.to_series().diff().dropna().dt.total_seconds() / 60.0
        gaps = int((diffs > expected * 1.5).sum())
    else:
        issues.append("timestamp_yok")

    if dup:
        issues.append(f"duplicate:{dup}")
    if nonmono:
        issues.append(f"sira_hatasi:{nonmono}")
    if gaps:
        issues.append(f"bosluk:{gaps}")

    # 4) symbol mapping
    expected_symbol = tr_candles.normalize_symbol(symbol)
    actual_symbol = str(f.attrs.get("symbol", expected_symbol))
    symbol_ok = actual_symbol == expected_symbol
    if not symbol_ok:
        issues.append(f"symbol_uyusmazligi:{actual_symbol}!={expected_symbol}")

    clean = not issues
    return {"ok": True, "bars": len(f), "issues": issues, "clean": clean,
            "duplicates": dup, "nonmonotonic": nonmono, "gaps": gaps,
            "ohlc_errors": ohlc_bad, "nonfinite": numeric_bad,
            "symbol_ok": symbol_ok, "live_allowed": False}


def audit(symbol: str = "BTC_TRY", timeframe: str = "4h",
          limit: int = 300) -> dict[str, Any]:
    frame = tr_candles.fetch(symbol, timeframe, limit)
    r = check_frame(frame, symbol, timeframe)
    if not r["ok"]:
        return {"ok": True, "verdict": "NO-GO", "clean": False, "bars": 0,
                "duplicates": 0, "nonmonotonic": 0, "gaps": 0, "symbol_ok": False,
                "issues": [str(r.get("reason", "veri_yok"))],
                "reason": "veri yoksa fail-closed, karar etkilemez",
                "live_allowed": False}
    return {"ok": True, "verdict": "NO-GO", "clean": r["clean"],
            "issues": r["issues"], "bars": r["bars"],
            "duplicates": r["duplicates"], "nonmonotonic": r["nonmonotonic"],
            "gaps": r["gaps"], "symbol_ok": r["symbol_ok"],
            "reason": ("veri bütünlüğü bozuksa tüm denetimler güvenilmez; "
                       "fail-closed, karar etkilemez"),
            "live_allowed": False}
