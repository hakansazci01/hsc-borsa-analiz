"""ÇOKLU ZAMAN ARALIĞI ANALİZİ — Meta ::DEV30 + Gemini.

5m/15m/1h/4h için aynı maliyet SONRASI NET/skor kartı hesabı.
Salt okunur, istekle çalışır, emir YOK, NO-GO korunur.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ui import backtest_scorecard as bs
from ui import grid_attribution as ga
from ui import tr_candles

INTERVALS = ("5m", "15m", "1h", "4h")
Fetcher = Callable[[str, str, int], Any]


def analyze(symbol: str = "BTC_TRY", *, limit: int = 100,
            fetcher: Fetcher | None = None) -> dict[str, Any]:
    get = fetcher or tr_candles.fetch
    rows: list[dict[str, Any]] = []
    for interval in INTERVALS:
        try:
            frame = get(symbol, interval, limit)
        except Exception as exc:
            frame = None
            reason = f"feed_hata:{type(exc).__name__}"
        else:
            reason = ""
        if frame is None or getattr(frame, "empty", True):
            rows.append({"interval": interval, "ok": False,
                         "reason": reason or "feed:veri_yok", "net": None})
            continue
        close = frame["Close"].tolist()
        if len(close) < 21:
            rows.append({"interval": interval, "ok": False,
                         "reason": "feed:cok_kisa", "net": None})
            continue
        er = ga.efficiency_ratio(close, 20)
        regs = (ga.classify_regimes(er["er"])["regimes"] if er["ok"]
                else ["yatay"] * len(close))
        sc = bs.scorecard(close, frame["High"].tolist(),
                          frame["Low"].tolist(), regs)
        if not sc["ok"]:
            rows.append({"interval": interval, "ok": False,
                         "reason": "skor:veri_yok", "net": None})
            continue
        rows.append({"interval": interval, "ok": True,
                     "net": sc.get("grid_net"), "hodl_net": sc.get("hodl_net"),
                     "beats_hodl": sc.get("grid_beats_hodl"),
                     "verdict": sc["verdict"], "reason": ""})

    valid = [r for r in rows if r["ok"] and r.get("net") is not None]
    best = max(valid, key=lambda r: r["net"])["interval"] if valid else None
    worst = min(valid, key=lambda r: r["net"])["interval"] if valid else None
    return {"ok": bool(valid), "verdict": "NO-GO", "live_allowed": False,
            "symbol": str(symbol).upper(), "rows": rows,
            "best_interval": best, "worst_interval": worst,
            "reason": "eğilim kanıttır, GO kanıtı değildir"}


def audit() -> dict[str, Any]:
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "intervals": len(INTERVALS), "live_allowed": False}
