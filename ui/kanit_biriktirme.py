# -*- coding: utf-8 -*-
"""::DEV193 — GERÇEK geçmiş fiyatlarla kağıt üstü kanıt biriktirme.

Tek bir saat yerine, gerçek mum verisi üzerinde birden çok oturumda
aynı kuralı çalıştırır; her oturumun komisyon sonrası netini yazdırır.
Amaç: "kâr var mı?" sorusuna ölçülebilir cevap biriktirmek.

Gerçek emir YOK. `ready` yalnızca kanıt eşiğine ulaşıldığını söyler;
karar her zaman NO-GO, GO vermez.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ui import auth

LEDGER = Path(auth.USERS_DIR) / "kanit_gozlemleri.jsonl"
MIN_SESSIONS = 5
MIN_TRADES = 30


def _ledger() -> Path:
    override = getattr(auth, "USERS_DIR", None)
    return Path(override) / "kanit_gozlemleri.jsonl" if override else LEDGER


def session(symbol: str, *, interval: str = "1m", limit: int = 500,
            price_source: Any = None) -> dict[str, Any]:
    """Bir sembol üzerinde tek oturumluk gerçek veri simülasyonu."""
    from ui import fee_model
    from ui.gercek_veri_paper_test import safety, simulate

    guard = safety()
    if not guard["safe"]:
        return {"ok": True, "ran": False, "reason": guard["verdict"],
                "verdict": "NO-GO", "live_allowed": False}
    source = price_source
    if source is None:
        from ui import binance_tr_bot as bt

        source = lambda sym, iv, lim: bt.klines(sym, interval=iv, limit=lim)
    try:
        frame = source(symbol, interval, limit)
    except Exception as exc:
        return {"ok": True, "ran": False, "reason": type(exc).__name__,
                "verdict": "NO-GO", "live_allowed": False}
    if frame is None or getattr(frame, "empty", True) or "Close" not in frame:
        return {"ok": True, "ran": False, "reason": "mum verisi yok",
                "verdict": "NO-GO", "live_allowed": False}
    prices = [float(x) for x in frame["Close"].tolist()]
    cost = float(fee_model.from_config().get("round_trip_taker_pct", 0)) * 100.0
    r = simulate(prices, cost_pct=cost)
    return {
        "ok": True, "ran": bool(r.get("ran")),
        "symbol": symbol, "interval": interval, "bars": len(prices),
        "cost_pct": round(cost, 6),
        "trades": int(r.get("trades") or 0),
        "wins": int(r.get("wins") or 0),
        "losses": int(r.get("losses") or 0),
        "net_pct": float(r.get("net_pct_total") or 0.0),
        "verdict": "NO-GO", "go": False, "live_allowed": False,
    }


def record(symbols: list[str] | None = None, *, sessions: int = 5,
           limit: int = 500, intervals: list[str] | None = None,
           price_source: Any = None) -> dict[str, Any]:
    """Birden çok oturum çalıştır, kanıt defterine ekle, özet dön.

    Farklı zaman aralığı ve örnek uzunluğu kullanılır; aynı 500 mumun
    tekrar tekrar sayılması "bağımsız kanıt" gibi gösterilmez.
    """
    syms = list(symbols or ["BTC_TRY", "ETH_TRY"])
    ivs = list(intervals or ["1m"])
    rows: list[dict[str, Any]] = []
    for i in range(max(1, int(sessions))):
        iv = ivs[i % len(ivs)]
        bars = limit + i * 50
        for sym in syms:
            rows.append(session(sym, interval=iv, limit=bars,
                                price_source=price_source))
    path = _ledger()
    path.parent.mkdir(parents=True, exist_ok=True)
    import json

    with path.open("a", encoding="utf-8") as fh:
        for row in rows:
            fh.write(auth._now() + " " + json.dumps(row, ensure_ascii=False) + "\n")
    return summary()


def summary() -> dict[str, Any]:
    """Defterdeki kanıttan hazırlık özeti; GO vermez."""
    path = _ledger()
    rows: list[dict[str, Any]] = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            marker = " {"
            if marker not in line:
                continue
            try:
                import json

                rows.append(json.loads("{" + line.split(marker, 1)[1]))
            except (ValueError, TypeError):
                continue
    ran = [r for r in rows if r.get("ran")]
    trades = sum(int(r.get("trades") or 0) for r in ran)
    wins = sum(int(r.get("wins") or 0) for r in ran)
    losses = sum(int(r.get("losses") or 0) for r in ran)
    net = round(sum(float(r.get("net_pct") or 0) for r in ran), 6)
    expectancy = round(net / trades, 6) if trades else None
    ready = (len(ran) >= MIN_SESSIONS and trades >= MIN_TRADES
             and expectancy is not None and expectancy > 0)
    return {
        "ok": True, "sessions": len(ran), "trades": trades,
        "wins": wins, "losses": losses,
        "net_pct_total": net, "expectancy_pct": expectancy,
        "min_sessions": MIN_SESSIONS, "min_trades": MIN_TRADES,
        "ready": ready,
        "verdict": "NO-GO", "go": False, "live_allowed": False,
        "not": ("Kanıt eşiği GO anlamına gelmez; gerçek emir kapalı kalır. "
                "Oturumlar örtüşen mumları içerebilir; bağımsız deneme değildir."),
    }
