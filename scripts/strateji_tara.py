"""Strateji tarama — gerçek Binance 1h mumları, maliyet sonrası, OOS ayrık.

Yalnızca ÖNERİ üretir; konfigürasyonu değiştirmez, emir göndermez.
"""
from __future__ import annotations

import json
import os
import pathlib
import statistics
import time

import numpy as np

import sys

ROOT = pathlib.Path(r"C:\Users\hakan\OneDrive\Desktop\al sat boto")
sys.path.insert(0, str(ROOT))

from ui import public_klines

OUT = ROOT / "users" / "strategy_research.json"
COST_PCT = float(os.environ.get("HSC_TEST_COST_PCT", "0.20"))  # tur başına gidiş-dönüş: komisyon + yay + kayma (temkinli)
SCAN_INTERVAL = os.environ.get("HSC_SCAN_INTERVAL", "1h")
SCAN_BARS = int(os.environ.get("HSC_SCAN_BARS", "1000"))


def ema(a: np.ndarray, n: int) -> np.ndarray:
    s = float(a[0])
    out = []
    for x in a:
        s = (x - s) * (2 / (n + 1)) + s
        out.append(s)
    return np.asarray(out)


def rsi(a: np.ndarray, n: int) -> np.ndarray:
    out = np.full(len(a), 50.0)
    for i in range(1, len(a)):
        d = a[i] - a[i - 1]
        g = max(d, 0)
        l = max(-d, 0)
        # Wilder
        if i == 1:
            ag, al = g, l
        else:
            ag = (ag * (n - 1) + g) / n
            al = (al * (n - 1) + l) / n
        out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def sma(a: np.ndarray, n: int) -> np.ndarray:
    return np.asarray([a[max(0, i - n + 1):i + 1].mean() for i in range(len(a))])


def run_rsi2(closes: np.ndarray, entry_rsi: float, target_pct: float,
             max_bars: int) -> list[float]:
    r2 = rsi(closes, 2)
    trades: list[float] = []
    i = 20
    while i < len(closes) - 1:
        if r2[i] < entry_rsi:
            entry = float(closes[i])
            en_iyi = 0.0
            for j in range(i + 1, min(i + max_bars + 1, len(closes))):
                en_iyi = max(en_iyi, (float(closes[j]) / entry - 1) * 100.0)
                if en_iyi >= target_pct or j == min(i + max_bars, len(closes) - 1):
                    trades.append(en_iyi - COST_PCT)
                    i = j + 1
                    break
            else:
                i += 1
        else:
            i += 1
    return trades


def run_strategy(closes: np.ndarray, ad: str) -> list[float]:
    """Pozisyon başına net % getiriler (maliyet sonrası)."""
    n = len(closes)
    trades: list[float] = []
    if ad == "rsi2_rev":
        r2 = rsi(closes, 2)
        i = 20
        while i < n - 1:
            if r2[i] < 10:
                entry = closes[i]
                best = 0.0
                for j in range(i + 1, min(i + 5, n)):
                    best = max(best, (closes[j] / entry - 1) * 100)
                    if best >= 1.5 or j == min(i + 4, n - 1):
                        trades.append(best - COST_PCT)
                        i = j + 1
                        break
                else:
                    i += 1
            else:
                i += 1
    elif ad == "ema_trend":
        e20, e50 = ema(closes, 20), ema(closes, 50)
        i, acik = 60, False
        entry = 0.0
        for i in range(60, n):
            if not acik and e20[i] > e50[i] and closes[i] > e20[i]:
                acik, entry = True, closes[i]
            elif acik and e20[i] < e50[i]:
                trades.append((closes[i] / entry - 1) * 100 - COST_PCT)
                acik = False
        if acik:
            trades.append((closes[-1] / entry - 1) * 100 - COST_PCT)
    elif ad == "mom_24":
        i = 24
        while i < n:
            ret = (closes[i] / closes[i - 24] - 1) * 100
            if ret > 1.0 and i + 24 < n:
                trades.append((closes[i + 24] / closes[i] - 1) * 100 - COST_PCT)
                i += 24
            else:
                i += 1
    elif ad == "bb_dip":
        m = sma(closes, 20)
        sd = np.asarray([closes[max(0, i - 19):i + 1].std() for i in range(n)])
        lower = m - 2 * sd
        i = 20
        while i < n - 1:
            if closes[i] < lower[i]:
                entry = closes[i]
                for j in range(i + 1, min(i + 13, n)):
                    if closes[j] > m[j] or j == min(i + 12, n - 1):
                        trades.append((closes[j] / entry - 1) * 100 - COST_PCT)
                        i = j + 1
                        break
            else:
                i += 1
    elif ad == "dca":
        # Basit DCA: her 6 barda bir eşit alım; ortalama maliyetin %3 üstünde sat.
        maliyet_adet = 0.0
        maliyet_top = 0.0
        for i in range(20, n):
            if i % 6 == 0:
                maliyet_adet += 1.0
                maliyet_top += float(closes[i])
                continue
            if maliyet_adet > 0:
                ort = maliyet_top / maliyet_adet
                if float(closes[i]) >= ort * 1.03:
                    trades.append((float(closes[i]) / ort - 1) * 100 - COST_PCT)
                    maliyet_adet, maliyet_top = 0.0, 0.0
        if maliyet_adet > 0:
            ort = maliyet_top / maliyet_adet
            trades.append((float(closes[-1]) / ort - 1) * 100 - COST_PCT)
    return trades


def maxdd(rets: list[float]) -> float:
    eq = np.cumsum(rets)
    return float(np.max(np.maximum.accumulate(np.concatenate(([0], eq)))[1:] - eq)) if rets else 0.0


def main() -> None:
    rapor: dict[str, object] = {
        "tarih": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "veri": "Binance public 1h kapanış",
        "cost_pct": COST_PCT,
        "not": "maliyet sonrası, 70/30 zaman bölmesi; yalnızca ÖNERİ, emir/config yok",
        "verdict": "ONERI",
        "live_allowed": False,
        "sonuclar": {},
    }
    for sym in ("BTCUSDT", "ETHUSDT"):
        bars = public_klines.fetch(sym, SCAN_INTERVAL, total=SCAN_BARS)
        closes = np.asarray([float(b[4]) for b in bars], dtype=float)
        if len(closes) < 300:
            rapor["sonuclar"][sym] = {"error": "yeterli veri yok", "bars": len(closes)}
            continue
        k = int(len(closes) * 0.70)
        # ::DEV — AI ajan getirilerinin çoğu piyasa yükselişidir (beta), alfa
        # değildir. Her stratejiyi aynı dönemde BTC tutma ile karşılaştır.
        bh_oos = (float(closes[-1]) / float(closes[k]) - 1.0) * 100.0
        split: dict[str, object] = {}
        for ad in ("rsi2_rev", "ema_trend", "mom_24", "bb_dip", "dca"):
            tr = run_strategy(closes, ad)
            oos = tr[max(1, int(len(tr) * 0.70)):]
            oos_net = round(sum(oos), 3)
            split[ad] = {
                "is_trades": len(tr[:max(1, int(len(tr) * 0.70))]),
                "is_net_pct": round(sum(tr[:max(1, int(len(tr) * 0.70))]), 3),
                "oos_trades": len(oos),
                "oos_net_pct": oos_net,
                "oos_excess_vs_bh_pct": round(oos_net - bh_oos, 3),
                "oos_win_rate": round(sum(1 for x in oos if x > 0) / len(oos), 4) if oos else 0,
                "oos_maxdd_pct": round(maxdd(oos), 3),
            }
        grid = []
        for _entry in (5.0, 10.0, 15.0):
            for _target in (1.0, 1.5, 2.0):
                for _bars in (2, 4, 8):
                    tr = run_rsi2(closes, _entry, _target, _bars)
                    oos = tr[max(1, int(len(tr) * 0.70)):]
                    net = round(sum(oos), 3)
                    grid.append({
                        "entry_rsi": _entry, "target_pct": _target,
                        "max_bars": _bars, "oos_trades": len(oos),
                        "oos_net_pct": net,
                        "oos_excess_vs_bh_pct": round(net - bh_oos, 3),
                        "oos_maxdd_pct": round(maxdd(oos), 3),
                    })
        grid.sort(key=lambda x: x["oos_excess_vs_bh_pct"], reverse=True)
        rapor["sonuclar"][sym] = {
            "bars": len(closes),
            "benchmark_bh_oos_pct": round(bh_oos, 3),
            "split": split,
            "rsi2_grid_top5": grid[:5],
            "deneme_sayisi": len(grid) + len(split),
        }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rapor, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(rapor, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
