"""BIST strateji karşılaştırması: gerçek günlük mumlarla 6 strateji.

Kullanım:
    python scripts/bist_strateji_karsilastirma.py [--rapor reports/x.md]
        [--semboller THYAO,GARAN,...] [--yil 5] [--oos-oran 0.3]

Veri borsapy'den (gerçek BIST günlük mumlar) çekilir. Her sembol ikiye
ayrılır: ilk (1-oos) eğitim, son oos oranı GÖRÜLMEMİŞ veri. Emir kapısı
NO-GO; bu betik yalnız ölçüm üretir, emir üretmez.
"""
from __future__ import annotations

import argparse
import pathlib
import statistics
import sys
import time

import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from ui import grid_attribution as ga  # noqa: E402
from ui import strategy_comparison as sc  # noqa: E402

SEMBOLLER = ["THYAO", "GARAN", "AKBNK", "ASELS", "SISE", "EREGL",
             "TUPRS", "KCHOL", "SAHOL", "BIMAS"]
STRATEJILER = ["HODL", "DCA", "GRID", "TREND", "MM", "BOLL"]


def _veri(sembol: str, yil: int) -> pd.DataFrame | None:
    import borsapy as bp

    df = bp.Ticker(sembol).history(period=f"{int(yil)}y", interval="1d")
    if df is None or getattr(df, "empty", True):
        return None
    return pd.DataFrame(df)[["Open", "High", "Low", "Close"]].dropna()


def _karsilastir(df: pd.DataFrame, sermaye: float) -> dict | None:
    if len(df) < 120:
        return None
    c = df["Close"].astype(float).tolist()
    h = df["High"].astype(float).tolist()
    l = df["Low"].astype(float).tolist()
    er = ga.efficiency_ratio(c, 20)
    regs = (ga.classify_regimes(er["er"])["regimes"]
            if er["ok"] else ["yatay"] * len(c))
    r = sc.compare(c, h, l, regs, capital=sermaye)
    if not r["ok"]:
        return None
    return {s: (r["rows"].get(s) or {}).get("net") for s in STRATEJILER}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sermaye", type=float, default=506.0)
    ap.add_argument("--semboller", default=",".join(SEMBOLLER))
    ap.add_argument("--yil", type=int, default=5)
    ap.add_argument("--oos-oran", type=float, default=0.3)
    ap.add_argument("--rapor", default="")
    args = ap.parse_args()

    oos_oran = min(max(args.oos_oran, 0.1), 0.6)
    isimler = [x.strip().upper() for x in args.semboller.split(",") if x.strip()]
    is_top: dict[str, list[float]] = {s: [] for s in STRATEJILER}
    oos_top: dict[str, list[float]] = {s: [] for s in STRATEJILER}
    oos_hodl_gecen = {s: 0 for s in STRATEJILER}
    satirlar: list[str] = []
    sayi = 0
    for sym in isimler:
        try:
            df = _veri(sym, args.yil)
        except Exception as exc:
            print(f"{sym:9s} veri hatası: {type(exc).__name__}")
            continue
        if df is None or len(df) < 300:
            print(f"{sym:9s} yetersiz veri")
            continue
        kes = int(len(df) * (1.0 - oos_oran))
        r_is = _karsilastir(df.iloc[:kes], args.sermaye)
        r_oos = _karsilastir(df.iloc[kes:], args.sermaye)
        if not r_is or not r_oos:
            print(f"{sym:9s} karşılaştırma yok")
            continue
        sayi += 1
        print(f"{sym:9s} IS/{len(df) - kes} OOS bar  OOS " + " ".join(
            f"{s}={r_oos[s]:+8.1f}" for s in STRATEJILER
            if r_oos[s] is not None))
        satirlar.append(
            f"| {sym} | {len(df) - kes} | " + " | ".join(
                "-" if r_oos[s] is None else f"{r_oos[s]:+.1f}"
                for s in STRATEJILER) + " |")
        for s in STRATEJILER:
            if r_is[s] is not None:
                is_top[s].append(float(r_is[s]))
            if r_oos[s] is not None:
                oos_top[s].append(float(r_oos[s]))
                if r_oos["HODL"] is not None and r_oos[s] > r_oos["HODL"]:
                    oos_hodl_gecen[s] += 1

    print(f"\n--- ÖZET ({sayi} hisse, OOS %{oos_oran * 100:.0f}) ---")
    ozet: list[str] = []
    for s in STRATEJILER:
        v = oos_top[s]
        if not v:
            continue
        is_ort = statistics.fmean(is_top[s]) if is_top[s] else float("nan")
        cizgi = (f"{s:6s} OOS ort={statistics.fmean(v):+9.1f} "
                 f"medyan={statistics.median(v):+9.1f} "
                 f"pozitif={sum(1 for x in v if x > 0)}/{len(v)} "
                 f"HODL'u geçen={oos_hodl_gecen[s]}/{sayi} "
                 f"(IS ort={is_ort:+.1f})")
        print(cizgi)
        ozet.append(f"| {s} | {is_ort:+.1f} | {statistics.fmean(v):+.1f} | "
                    f"{statistics.median(v):+.1f} | "
                    f"{sum(1 for x in v if x > 0)}/{len(v)} | "
                    f"{oos_hodl_gecen[s]}/{sayi} |")

    if args.rapor:
        yol = pathlib.Path(args.rapor)
        yol.parent.mkdir(parents=True, exist_ok=True)
        basliklar = " | ".join(STRATEJILER)
        icerik = f"""# BIST Strateji Karşılaştırması (Walk-forward)

Tarih: {time.strftime("%Y-%m-%d %H:%M")} · Sermaye: {args.sermaye:.0f} TL ·
Veri: borsapy günlük mumlar ({args.yil} yıl) · Eğitim: ilk
%{(1 - oos_oran) * 100:.0f} · **Görülmemiş (OOS)**: son %{oos_oran * 100:.0f} ·
Maliyet sonrası NET

**NO-GO**: Bu rapor yalnız ölçümdür; gerçek emir üretmez ve kapıyı açmaz.

## Hisse bazında OOS net TL

| Hisse | OOS bar | {basliklar} |
|---|---|---|
""" + "\n".join(satirlar) + f"""

## Özet (OOS)

| Strateji | IS ort. | OOS ort. | OOS medyan | OOS pozitif | OOS HODL'u geçen |
|---|---|---|---|---|---|
""" + "\n".join(ozet) + "\n"
        yol.write_text(icerik, encoding="utf-8")
        print("rapor yazıldı:", yol)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
