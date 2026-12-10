"""::DEV203 — Ulaşılabilir en geniş veriyle strateji taraması.

Dört sinyal ailesi × üç maliyet çarpanı × taker/maker × üç varlık ×
iki zaman aralığı. Çoklu test düzeltmesi (DSR) ve PBO uygulanır;
kazanan seçmek yerine TÜM sonuçlar raporlanır.

Gerçek emir YOK. Hiçbir aday GO vermez.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ui import binance_tr_bot as bt
from ui import bnb_public_data as bd
from ui import cost_aware_strategy as cas
from ui import fee_model, order_gate, scientific


def breakout_signal(prices: list[float], window: int = 20) -> list[float]:
    out: list[float] = []
    for i in range(len(prices)):
        chunk = prices[max(0, i - window + 1):i + 1]
        peak = max(chunk) if chunk else 0
        out.append((prices[i] / peak - 1.0) if peak > 0 else 0.0)
    return out


def momentum_signal(prices: list[float], window: int = 10) -> list[float]:
    return [(prices[i] / prices[i - window] - 1.0)
            if i >= window and prices[i - window] > 0 else 0.0
            for i in range(len(prices))]


def families(prices: list[float]) -> dict[str, list[float]]:
    return {
        "trend": cas.trend_signal(prices),
        "meanrev": cas.meanrev_signal(prices),
        "breakout": breakout_signal(prices),
        "momentum": momentum_signal(prices),
    }


def sweep(prices: list[float], *, folds: int = 10,
          symbol: str = "", interval: str = "") -> list[dict[str, Any]]:
    """Tek varlık/zaman aralığı için tüm adayları ölçer."""
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return []
    series = [float(x) for x in prices if float(x) > 0]
    if len(series) < 200:
        return []
    model = fee_model.from_config()
    costs = {
        "taker": float(model.get("round_trip_taker_pct", 0)) * 100.0,
        "maker": float(model.get("round_trip_maker_pct", 0)) * 100.0,
    }
    size = max(50, len(series) // folds)
    signals = families(series)
    out: list[dict[str, Any]] = []
    for name, sig in signals.items():
        for mode, cost in costs.items():
            for lam in (1.5, 2.0, 3.0):
                trials: list[np.ndarray] = []
                full = cas.backtest(series, sig, cost_pct=cost, lam=lam)
                for start in range(0, len(series) - size, size):
                    r = cas.backtest(series[start:start + size + 1],
                                     sig[start:start + size + 1],
                                     cost_pct=cost, lam=lam)
                    if r.get("ran"):
                        trials.append(np.asarray(r["returns"], dtype=float))
                if len(trials) < 2:
                    continue
                dsr = scientific.deflated_sharpe(trials)
                pbo = scientific.pbo_cscv(trials)
                out.append({
                    "symbol": symbol, "interval": interval,
                    "family": name, "mode": mode, "lambda": lam,
                    "bars": len(series),
                    "net_pct": full.get("net_pct"),
                    "trades": full.get("trades"),
                    "dsr": dsr.get("dsr"),
                    "pbo": pbo.get("pbo"),
                    "passes": (float(full.get("net_pct") or 0) > 0
                               and int(full.get("trades") or 0) >= 30
                               and float(dsr.get("dsr") or 0) >= 0.95
                               and float(pbo.get("pbo") or 1) < 0.1),
                })
    return out


def collect() -> list[dict[str, Any]]:
    from ui import public_klines as pk

    rows: list[dict[str, Any]] = []
    for sym in ("BTC_TRY", "ETH_TRY"):
        for iv in ("1h", "4h"):
            frame = bt.klines(sym, interval=iv, limit=2000)
            if frame is not None and not getattr(frame, "empty", True):
                rows += sweep(frame["Close"].tolist(), symbol=sym, interval=iv)

    # ::DEV205 — sayfalı public veriyle daha uzun geçmiş (USD→TRY çevrimli).
    rate = bd.usdtry()
    if rate:
        for sym in ("BTCUSDT", "ETHUSDT", "BNBUSDT"):
            for iv in ("1h", "4h"):
                klines = pk.fetch(sym, iv, total=4000)
                prices = [float(r[4]) * rate for r in klines
                          if float(r[4]) > 0]
                if prices:
                    rows += sweep(prices, symbol=f"{sym}_TRY", interval=iv)
    else:
        prices, _ = bd.bnb_try_closes(interval="1h", limit=1000)
        if prices:
            rows += sweep(prices, symbol="BNB_TRY", interval="1h")
    return rows
