"""GERÇEK SEMBOL VERİSİ İLE PORTFÖYÜ YENİLE — Meta ::DEV19.

Herhangi bir geçerli çiftin (ör. BTC_TRY, SOL_TRY, DOGE_TRY) mum verisini
TEK doğru kaynaktan (ui.tr_candles) okur, maliyet SONRASI NET skorunu üretir
ve portföy defterine yazar. Gerçek veri yoksa UYDURMA fiyat üretilmez:
dürüstçe ``feed:veri_yok`` döner.

Ağ çağrısı yalnızca OKUMA; emir YOK, secret YOK, NO-GO korunur.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ui import backtest_scorecard as bs
from ui import grid_attribution as ga
from ui import portfolio as pf
from ui import quote_currency as qc
from ui import tr_candles

Fetcher = Callable[[str, str, int], Any]


def _score(symbol: str, frame: Any) -> dict[str, Any]:
    if frame is None or not hasattr(frame, "empty") or frame.empty:
        return {"ok": False, "reason": "feed:veri_yok"}
    close = frame["Close"].tolist()
    if len(close) < 21:
        return {"ok": False, "reason": "feed:cok_kisa"}
    er = ga.efficiency_ratio(close, 20)
    regs = (ga.classify_regimes(er["er"])["regimes"] if er["ok"]
            else ["yatay"] * len(close))
    sc = bs.scorecard(close, frame["High"].tolist(),
                      frame["Low"].tolist(), regs)
    if not sc["ok"]:
        return {"ok": False, "reason": "feed:skor_yok"}
    return {"ok": True, "net": sc.get("grid_net"),
            "hodl_net": sc.get("hodl_net"), "verdict": sc["verdict"]}


def _gecerli_sembol(sym: str) -> bool:
    """Taban + bilinen quote içeren çift mi? (ör. DOGE_TRY, BTCUSDT).

    G8: fiyat kaynağı artık yalnız BTC/ETH değil; ancak sembol biçimi
    geçerli değilse ağa çıkılmaz ve uydurma fiyat üretilmez.
    """
    a = qc.ayristir(sym)
    return bool(a["base"]) and bool(a["quote"])


def refresh_symbol(symbol: str, *, interval: str = "4h", limit: int = 100,
                   fetcher: Fetcher | None = None) -> dict[str, Any]:
    sym = str(symbol).strip().upper()
    if not _gecerli_sembol(sym):
        return {"ok": False, "reason": "feed:sembol_desteklenmiyor",
                "symbol": sym, "live_allowed": False}
    get = fetcher or tr_candles.fetch
    try:
        frame = get(sym, interval, limit)
    except Exception as exc:
        return {"ok": False, "reason": f"feed:hata:{type(exc).__name__}",
                "symbol": sym, "live_allowed": False}
    scored = _score(sym, frame)
    if not scored["ok"]:
        return {**scored, "symbol": sym, "live_allowed": False}
    pf.record_symbol(sym, net=scored["net"], hodl_net=scored["hodl_net"])
    return {"ok": True, "symbol": sym, "net": scored["net"],
            "hodl_net": scored["hodl_net"], "verdict": "NO-GO",
            "live_allowed": False}


def refresh_all(symbols: tuple[str, ...] = ("BTC_TRY", "ETH_TRY"),
                *, fetcher: Fetcher | None = None) -> dict[str, Any]:
    rows = [refresh_symbol(s, fetcher=fetcher) for s in symbols]
    return {"ok": any(r["ok"] for r in rows), "verdict": "NO-GO",
            "rows": rows, "portfolio": pf.aggregate(), "live_allowed": False}
