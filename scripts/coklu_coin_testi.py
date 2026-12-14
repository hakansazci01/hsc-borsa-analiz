"""Çoklu-coin strateji karşılaştırması (Kaggle 1h OHLCV → 4h).

Kullanım:
    python scripts/coklu_coin_testi.py --veri <csv klasoru>

CSV'ler `Date,Symbol,Open,High,Low,Close,...` biçiminde olmalı
(ör. Kaggle `franoisgeorgesjulien/crypto`). Ağ YOK; yalnız okuma/analiz.
Emir kapısı NO-GO; bu betik emir üretmez.
"""
from __future__ import annotations

import argparse
import pathlib
import statistics
import sys

import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from ui import grid_attribution as ga  # noqa: E402
from ui import strategy_comparison as sc  # noqa: E402

SEMBOLLER = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
             "ADAUSDT", "AVAXUSDT", "LINKUSDT", "DOTUSDT", "ATOMUSDT"]
STRATEJILER = ["HODL", "DCA", "GRID", "TREND", "MM", "BOLL"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--veri", required=True, help="CSV klasörü")
    ap.add_argument("--sermaye", type=float, default=506.0)
    ap.add_argument("--semboller", default=",".join(SEMBOLLER))
    args = ap.parse_args()
    kok = pathlib.Path(args.veri)
    if not kok.is_dir():
        print("veri klasörü yok:", kok)
        return 1
    toplam: dict[str, list[float]] = {s: [] for s in STRATEJILER}
    hodl_gecen = {s: 0 for s in STRATEJILER}
    sayi = 0
    for sym in [x.strip().upper() for x in args.semboller.split(",") if x.strip()]:
        yol = next(iter(kok.glob(f"*_{sym}_1h*.csv")), None)
        if yol is None:
            print(f"{sym:9s} dosya yok")
            continue
        df = pd.read_csv(yol, parse_dates=["Date"], index_col="Date")
        df.index = pd.to_datetime(df.index, errors="coerce")
        df = df[df.index.notna()]
        df = df[["Open", "High", "Low", "Close"]].dropna()
        df = df.resample("4h").agg({"Open": "first", "High": "max",
                                   "Low": "min", "Close": "last"}).dropna()
        if len(df) < 300:
            print(f"{sym:9s} yetersiz bar: {len(df)}")
            continue
        c = df["Close"].astype(float).tolist()
        h = df["High"].astype(float).tolist()
        l = df["Low"].astype(float).tolist()
        er = ga.efficiency_ratio(c, 20)
        regs = (ga.classify_regimes(er["er"])["regimes"]
                if er["ok"] else ["yatay"] * len(c))
        r = sc.compare(c, h, l, regs, capital=args.sermaye)
        if not r["ok"]:
            print(f"{sym:9s} karşılaştırma yok")
            continue
        sayi += 1
        satir = {s: (r["rows"].get(s) or {}).get("net") for s in STRATEJILER}
        print(f"{sym:9s} bar={len(c):5d} " + " ".join(
            f"{s}={satir[s]:+8.1f}" for s in STRATEJILER
            if satir[s] is not None))
        for s in STRATEJILER:
            if satir[s] is not None:
                toplam[s].append(float(satir[s]))
                if satir["HODL"] is not None and satir[s] > satir["HODL"]:
                    hodl_gecen[s] += 1
    print(f"\n--- ÖZET ({sayi} coin, {args.sermaye:.0f} TL, 4h) ---")
    for s in STRATEJILER:
        v = toplam[s]
        if v:
            print(f"{s:6s} ort={statistics.fmean(v):+9.1f} "
                  f"medyan={statistics.median(v):+9.1f} "
                  f"pozitif={sum(1 for x in v if x > 0)}/{len(v)} "
                  f"HODL'u geçen={hodl_gecen[s]}/{sayi}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
