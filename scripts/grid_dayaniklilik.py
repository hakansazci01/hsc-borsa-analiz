"""GRID parametre dayanıklılığı + PBO/DSR (gerçek BIST verisi).

Her hisse için GRID seviye setleri birer "deneme"dir:
  * Dayanıklılık: varyantların kaçı pozitif, net dağılımı.
  * PBO: CSCV ile aşırı uyum olasılığı (ui.scientific.pbo_cscv).
  * DSR: şişirilmiş Sharpe olasılığı (ui.scientific.deflated_sharpe).

Salt ölçüm: emir üretmez, kapıyı açmaz (NO-GO).

Kullanım:
    python scripts/grid_dayaniklilik.py [--rapor reports/x.md]
"""
from __future__ import annotations

import argparse
import math
import pathlib
import statistics
import sys
import time

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from ui import grid_attribution as ga  # noqa: E402
from ui import queue_fill_model as qfm  # noqa: E402
from ui import scientific  # noqa: E402

SEMBOLLER = ["THYAO", "GARAN", "AKBNK", "ASELS", "SISE", "EREGL",
             "TUPRS", "KCHOL", "SAHOL", "BIMAS", "YKBNK", "ISCTR",
             "HALKB", "VAKBN", "PETKM", "PGSUS", "TAVHL", "FROTO",
             "TOASO", "ARCLK", "VESTL", "KOZAA", "KOZAL", "ODAS",
             "ENJSA", "ZOREN", "TTKOM", "TCELL", "MGROS", "AEFES"]
VARYANTLAR = [
    (0.01, 0.02),
    (0.02, 0.03),
    (0.01, 0.02, 0.03),
    (0.005, 0.01, 0.02),
    (0.02,),
    (0.03,),
]


def _veri(sembol: str, yil: int, aralik: str = "1d", periyot: str = ""):
    import borsapy as bp

    donem = periyot or f"{int(yil)}y"
    df = bp.Ticker(sembol).history(period=donem, interval=aralik)
    if df is None or getattr(df, "empty", True):
        return None
    return df.dropna(subset=["Close", "High", "Low"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--semboller", default=",".join(SEMBOLLER))
    ap.add_argument("--yil", type=int, default=5)
    ap.add_argument("--aralik", default="1d", help="mum aralığı: 1d, 1h, 15m")
    ap.add_argument("--periyot", default="", help="borsapy periyodu (ör. 1mo, 5d)")
    ap.add_argument("--sermaye", type=float, default=506.0)
    ap.add_argument("--rapor", default="")
    args = ap.parse_args()

    denemeler: list[list[float]] = [[] for _ in VARYANTLAR]
    dolum: dict[float, list[float]] = {1.0: [], 0.7: [], 0.5: [], 0.3: []}
    drawdownlar: list[float] = []
    dolumlar: list[int] = []
    satirlar: list[str] = []
    sayi = 0
    for sym in [x.strip().upper() for x in args.semboller.split(",") if x.strip()]:
        try:
            df = _veri(sym, args.yil, args.aralik, args.periyot)
        except Exception as exc:
            print(f"{sym:9s} veri hatası: {type(exc).__name__}")
            continue
        if df is None or len(df) < 300:
            print(f"{sym:9s} yetersiz veri")
            continue
        c = df["Close"].astype(float).tolist()
        h = df["High"].astype(float).tolist()
        l = df["Low"].astype(float).tolist()
        er = ga.efficiency_ratio(c, 20)
        regs = (ga.classify_regimes(er["er"])["regimes"]
                if er["ok"] else ["yatay"] * len(c))
        netler = []
        temel_gross = temel_cap = temel_pnl = temel_fills = None
        for i, lv in enumerate(VARYANTLAR):
            r = ga.simulate_grid(c, h, l, regs, levels=lv, capital=args.sermaye)
            if not r["ok"]:
                netler.append(None)
                continue
            netler.append(float(r["total_pnl"]))
            denemeler[i].extend(float(x) for x in r["pnl"])
            if i == VARYANTLAR.index((0.01, 0.02, 0.03)):
                temel_gross = float(r["total_pnl"]) + float(r["fees"])
                temel_cap = float(r["capital"])
                temel_pnl = r["pnl"]
                temel_fills = r["fills"]
        gecerli = [x for x in netler if x is not None]
        if not gecerli:
            continue
        sayi += 1
        if temel_pnl:
            birikim = np.cumsum(np.asarray(temel_pnl, dtype=float))
            dd = birikim - np.maximum.accumulate(birikim)
            drawdownlar.append(float(abs(dd.min())))
            dolumlar.append(int(temel_fills or 0))
        if temel_gross is not None and temel_cap:
            gross_bps = temel_gross / temel_cap * 10000.0
            for af in dolum:
                d = qfm.backtest_correction(gross_bps, assumed_fill=1.0,
                                            actual_fill=af, cost_bps=60.0)
                if d.get("ok"):
                    dolum[af].append(float(d["real_net_bps"]))
        poz = sum(1 for x in gecerli if x > 0)
        print(f"{sym:9s} varyant {poz}/{len(gecerli)} pozitif  "
              f"ort={statistics.fmean(gecerli):+8.1f} "
              f"std={statistics.pstdev(gecerli) if len(gecerli) > 1 else 0:7.1f}")
        satirlar.append(
            f"| {sym} | {poz}/{len(gecerli)} | {statistics.fmean(gecerli):+.1f} | "
            f"{(statistics.pstdev(gecerli) if len(gecerli) > 1 else 0):.1f} |")

    if sayi == 0:
        print("hiç hisse işlenemedi")
        return 1

    pbo = scientific.pbo_cscv(denemeler)
    dsr = scientific.deflated_sharpe(denemeler, n_trials=len(VARYANTLAR))

    print(f"\n--- {sayi} hisse, {len(VARYANTLAR)} varyant ---")
    print("PBO:", {k: pbo.get(k) for k in ("available", "pbo", "reason") if k in pbo})
    print("DSR:", {k: dsr.get(k) for k in
                   ("available", "dsr", "sharpe", "reason") if k in dsr})
    if drawdownlar:
        print(f"MAKS DRAWDOWN (TL): medyan={statistics.median(drawdownlar):.1f} "
              f"en kotu={max(drawdownlar):.1f} · "
              f"DOLUM: medyan={statistics.median(dolumlar):.0f} "
              f"toplam={sum(dolumlar)}")

    dolum_ozet = []
    print("Kuyruk duyarlılığı (dolum olasılığı → pozitif hisse):")
    for af, vals in dolum.items():
        if not vals:
            continue
        poz = sum(1 for v in vals if v > 0)
        cizgi = (f"  p={af:.1f}  pozitif={poz}/{len(vals)}  "
                 f"ort={statistics.fmean(vals):+.1f} bps")
        print(cizgi)
        dolum_ozet.append(f"| {af:.1f} | {poz}/{len(vals)} | "
                          f"{statistics.fmean(vals):+.1f} |")

    if args.rapor:
        yol = pathlib.Path(args.rapor)
        yol.parent.mkdir(parents=True, exist_ok=True)
        pbo_s = pbo.get("pbo") if pbo.get("available") else pbo.get("reason", "yok")
        dsr_s = dsr.get("dsr") if dsr.get("available") else dsr.get("reason", "yok")
        icerik = f"""# GRID Dayanıklılık + PBO/DSR

Tarih: {time.strftime("%Y-%m-%d %H:%M")} · Veri: borsapy günlük · Sermaye {args.sermaye:.0f} TL

**NO-GO**: Salt ölçüm; emir üretmez, kapıyı açmaz.

Varyantlar (GRID seviye setleri): {", ".join(str(v) for v in VARYANTLAR)}

## Hisse bazında varyant dayanıklılığı

| Hisse | Pozitif varyant | Ort. net TL | Std TL |
|---|---|---|---|
""" + "\n".join(satirlar) + f"""

## Aşırı-uyum istatistikleri

- **PBO (CSCV)**: {pbo_s}
- **DSR (şişirilmiş Sharpe)**: {dsr_s}

## Kuyruk dolum duyarlılığı

İyimser dolum varsayımı (p=1,0) yerine gerçekçi dolum olasılıkları
(ui.queue_fill_model.backtest_correction; 60 bps maliyet):

| Dolum olasılığı | Pozitif hisse | Ort. net (bps) |
|---|---|---|
""" + "\n".join(dolum_ozet) + f"""

Yorum: PBO düşük (<0,5) iyi; DSR yüksek (>0,95) iyi. Eşik geçilse bile
gerçek emir için ek kanıt ve insan arm anahtarı gerekir.
"""
        yol.write_text(icerik, encoding="utf-8")
        print("rapor yazıldı:", yol)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
