"""P0-64 — giriş kapısı + izleyen stop düzeltmesinin dönem dayanıklılığı.

Tek OOS dilimine bağlı kalmadan: BTC_TRY ve ETH_TRY verisinin erken/orta/son
üçte birlik dönemlerinde aynı maliyet modeliyle (taker tur 0,60 puan) ölçüm.
İzleyen stop (mevcut) ile yalnız ilk ATR stopu (düzeltme öncesi taban) yan yana.

Not: P0-56/P0-57 kod referansları repoda bulunamadı; burada mevcut giriş
sinyali (`trend_sinyalleri`) ve çıkış kuralı ölçülür. Yayın yok.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from scripts import p0_69_strateji_ailesi as p69  # noqa: E402
from scripts import p0_70_trend_dogrulama as p70  # noqa: E402
from scripts import p0_70b_trend_varyant as p70b  # noqa: E402

MALIYET = 0.60
MA = (20, 100)
ATR_MULT = 2.0
DILIM = ("erken", "orta", "son")


def dilimler(df: pd.DataFrame, adet: int = 3) -> dict[str, pd.DataFrame]:
    """Veriyi zaman sırasıyla eşit dilimlere böl (çakışmaz, tümü kapsanır)."""
    n = len(df)
    sinir = [round(n * i / adet) for i in range(adet + 1)]
    adlar = DILIM if adet == 3 else tuple(f"d{i+1}" for i in range(adet))
    return {ad: df.iloc[sinir[i]:sinir[i + 1]]
            for i, ad in enumerate(adlar) if sinir[i + 1] > sinir[i]}


def simule_sabit_stop(close: np.ndarray, atr: np.ndarray, sinyal: np.ndarray,
                      atr_mult: float, *, cost_pct: float,
                      start: int = 0, end: int | None = None) -> list[float]:
    """Taban: izleyen stop YOK; çıkış yalnız girişteki ilk ATR stopu."""
    n = len(close)
    end = n if end is None else min(int(end), n)
    start = max(0, int(start))
    netler: list[float] = []
    poz: dict[str, float] | None = None
    for i in range(start, end):
        c = float(close[i])
        if poz is None:
            if i > start and bool(sinyal[i]):
                poz = {"giris": c, "stop": c - float(atr_mult) * float(atr[i])}
            continue
        if c <= poz["stop"]:
            p69._kapat(netler, poz["giris"], c, float(cost_pct))
            poz = None
    if poz is not None and end > start:
        p69._kapat(netler, poz["giris"], float(close[end - 1]), float(cost_pct))
    return netler


def _satir(sembol: str, dilim: str, tip: str, netler: list[float]) -> dict[str, Any]:
    o = p69.ozet_detay(netler, MALIYET)
    return {"sembol": sembol, "dilim": dilim, "tip": tip,
            "islem": o.get("islem"), "pf": o.get("profit_factor"),
            "net_ort": o.get("ortalama_net"), "net_toplam": o.get("net_toplam_puan"),
            "ucret_payi": p70b.ucret_payi(o)}


def kosum(df: pd.DataFrame, sembol: str, *, fold: int = 4) -> list[dict[str, Any]]:
    satirlar: list[dict[str, Any]] = []
    for ad, parca in dilimler(df).items():
        c = parca["Close"].astype(float).to_numpy()
        a = p69.p026._atr(parca)
        s = p69.trend_sinyalleri(c, MA[0], MA[1])
        izleyen: list[float] = []
        sabit: list[float] = []
        for _ts, _te, _os, _oe in p70.foldlari(len(parca), windows=fold):
            izleyen.extend(p69.simule_trend(c, a, s, ATR_MULT, cost_pct=MALIYET,
                                            start=_os, end=_oe))
            sabit.extend(simule_sabit_stop(c, a, s, ATR_MULT, cost_pct=MALIYET,
                                           start=_os, end=_oe))
        satirlar.append(_satir(sembol, ad, "izleyen_stop", izleyen))
        satirlar.append(_satir(sembol, ad, "sabit_ilk_stop", sabit))
    return satirlar


def kosum_hepsi(veriler: dict[str, pd.DataFrame]) -> dict[str, Any]:
    satirlar: list[dict[str, Any]] = []
    for sembol, df in veriler.items():
        satirlar.extend(kosum(df, sembol))
    return {"ok": True, "maliyet_puan": MALIYET, "satirlar": satirlar}


def yazdir(s: dict[str, Any]) -> None:
    print(f"maliyet={s['maliyet_puan']} puan · izleyen stop vs sabit ilk stop")
    print("| sembol | dilim | tip | işlem | OOS PF | net ort. | ücret payı |")
    print("|---|---|---|---|---|---|---|")
    for r in s["satirlar"]:
        print(f"| {r['sembol']} | {r['dilim']} | {r['tip']} | {r['islem']} | "
              f"{r['pf']} | {r['net_ort']} | {r['ucret_payi']} |")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="P0-64 dönem dayanıklılığı")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        veriler = {
            "BTCTRY": p70.veri_cek(parca=6, aralik="4h", sembol="BTCTRY"),
            "ETH_TRY": p70.veri_cek(parca=6, aralik="4h", sembol="ETH_TRY"),
        }
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "neden": f"veri_cekilemedi: {exc}"},
                         ensure_ascii=False))
        return 1
    s = kosum_hepsi(veriler)
    if args.json:
        print(json.dumps(s, ensure_ascii=False, indent=2, default=str))
    else:
        yazdir(s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
