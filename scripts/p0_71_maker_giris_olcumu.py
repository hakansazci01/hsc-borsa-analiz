"""P0-71 — maker (limit post-only) giriş + gerçekçi dolum ölçümü (salt rapor).

Aynı veri ve walk-forward düzeni: P0-63 (P0-60 `_veri_yukle(12000)`,
BTC/ETH × 5m/15m/1h, 4 fold, purge 30, embargo 3).
  market : bugünkü taker giriş (P0-63 simule, fill="taker", ücret 0,60 puan)
  limit  : tetikte post-only limit = kapanış - 1 tick (~%0,01 altı);
           emir SONRAKİ mumda Low <= limit ise dolar (entry_limit_timeout_sec=30
           sn, 5m/15m/1h mumlarının tamamında ≤1 mum); dolmazsa iptal = işlem
           yok. Giriş maker (0,40 puan), hedef maker (High >= hedef → hedef
           fiyatı), stop/dönem sonu market (taker 0,60 puan).
Dosya yazmaz, canlıya parametre yayınlamaz.
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from borsa_bot.backtest import walk_forward_folds  # noqa: E402
from scripts import ilk_parametre_yayinla as p026  # noqa: E402
from scripts import p0_60_backtest_olcum as p060  # noqa: E402
from scripts import p0_63_maliyet_olcumu as p063  # noqa: E402
from ui import olasilik_motor as om  # noqa: E402

TICK_ORANI = 0.0001  # ~1 tick (yaygın TR pariteleri); duyarlılık: 0.0002


def simule_limit(close, high, low, atr, atr_pct, atr_mult, hedef_pct, *,
                 maker_cost_pct, taker_cost_pct, tick_orani=0.0001,
                 max_loss_pct=0.05, start=0, end=None):
    n = len(close)
    end = n if end is None else min(int(end), n)
    start = max(0, int(start))
    adim = float(hedef_pct) / 100.0
    netler, ucretler = [], []
    sayac = {"tetik": 0, "dolan": 0}
    poz = None
    referans = float(close[start]) if end > start else 0.0
    for i in range(start, end):
        c, h, lw = float(close[i]), float(high[i]), float(low[i])
        if poz is None:
            if i <= start:
                continue
            limit = referans * (1.0 - adim)
            if c <= limit:
                sayac["tetik"] += 1
                # post-only alış: kapanış - 1 tick (kaba; gerçek tick sembole özgü)
                emir = c * (1.0 - tick_orani)
                # 30 sn < 1 mum: yalnız sonraki mumda dolabilir
                if i + 1 < end and float(low[i + 1]) <= emir:
                    sayac["dolan"] += 1
                    giris = emir
                    if not p060.giris_izinli(giris, float(atr_pct[i]), maker_cost_pct,
                                             max_loss_pct):
                        continue
                    poz = {"giris": giris, "peak": giris, "giris_bar": i + 1}
                    # dolum mumunun kendisinde hedef/stop kontrolü de yap
                    j = i + 1
                    c2, h2 = float(close[j]), float(high[j])
                    poz["peak"] = max(poz["peak"], c2)
                    hedef = giris * (1.0 + adim)
                    if h2 >= hedef:
                        brut = (hedef / giris - 1.0) * 100.0
                        netler.append(round(brut - maker_cost_pct, 8))
                        ucretler.append(round(maker_cost_pct, 8))
                        referans, poz = hedef, None
                    else:
                        stop = om.pozisyon_stopu(giris, poz["peak"], c2,
                                                 float(atr_pct[j]),
                                                 atr_mult=float(atr_mult),
                                                 cost_pct=maker_cost_pct / 100.0)
                        if c2 <= stop:
                            brut = (c2 / giris - 1.0) * 100.0
                            netler.append(round(brut - taker_cost_pct, 8))
                            ucretler.append(round(taker_cost_pct, 8))
                            referans, poz = c2, None
            continue
        if i <= poz["giris_bar"]:
            continue
        c, h = float(close[i]), float(high[i])
        poz["peak"] = max(poz["peak"], c)
        hedef = poz["giris"] * (1.0 + adim)
        if h >= hedef:
            brut = (hedef / poz["giris"] - 1.0) * 100.0
            netler.append(round(brut - maker_cost_pct, 8))
            ucretler.append(round(maker_cost_pct, 8))
            referans, poz = hedef, None
            continue
        stop = om.pozisyon_stopu(poz["giris"], poz["peak"], c,
                                 float(atr_pct[i]), atr_mult=float(atr_mult),
                                 cost_pct=maker_cost_pct / 100.0)
        if c <= stop:
            brut = (c / poz["giris"] - 1.0) * 100.0
            netler.append(round(brut - taker_cost_pct, 8))
            ucretler.append(round(taker_cost_pct, 8))
            referans, poz = c, None
    if poz is not None and end > start:
        c = float(close[end - 1])
        brut = (c / poz["giris"] - 1.0) * 100.0
        netler.append(round(brut - taker_cost_pct, 8))
        ucretler.append(round(taker_cost_pct, 8))
    return netler, ucretler, sayac


def kosum(limit=12000):
    import pandas as pd
    u = p063.ucret_bilgisi()
    taker, maker = float(u["taker_puan"]), float(u["maker_puan"])
    kom = float(u["komisyon_puani"])
    veriler, _eksik = p060._veri_yukle(limit, ilerleme=False)
    kom_tr = p063.kombinasyonlar(p063.HEDEFLER_MEVCUT, 0.0, kom)
    sonuc = {}
    for mod in ("market", "limit"):
        netler = {"egitim": [], "oos": []}
        ucretler = {"egitim": [], "oos": []}
        tetik = dolan = 0
        for (sym, iv), frame in veriler.items():
            frame = frame.copy()
            frame.index = pd.to_datetime(frame.index)
            close = frame["Close"].astype(float).to_numpy()
            high = frame["High"].astype(float).to_numpy()
            low = frame["Low"].astype(float).to_numpy()
            atr = p026._atr(frame)
            atr_pct = np.divide(atr, np.where(close > 0, close, np.nan)) * 100.0
            atr_pct = np.nan_to_num(atr_pct, nan=0.0, posinf=0.0, neginf=0.0)
            folds = walk_forward_folds(len(close), windows=p026.WINDOWS,
                                       purge_bars=p026.PURGE_BARS,
                                       embargo_bars=p026.EMBARGO_BARS)
            for ts, te, ss, se in folds:
                skor = {}
                for k in kom_tr:
                    if mod == "market":
                        tr, _ = p063.simule(close, high, low, atr, atr_pct, k[0], k[1],
                                            cost_pct=taker, fill="taker",
                                            start=ts, end=te)
                    else:
                        tr, _, _ = simule_limit(close, high, low, atr, atr_pct, k[0], k[1],
                                                maker_cost_pct=maker,
                                                taker_cost_pct=taker, start=ts, end=te)
                    skor[k] = float(np.mean(tr)) if tr else float("-inf")
                sec = p060._secim(skor)
                if mod == "market":
                    en, eu = p063.simule(close, high, low, atr, atr_pct, sec[0], sec[1],
                                         cost_pct=taker, fill="taker", start=ts, end=te)
                    on, ou = p063.simule(close, high, low, atr, atr_pct, sec[0], sec[1],
                                         cost_pct=taker, fill="taker", start=ss, end=se)
                else:
                    en, eu, _ = simule_limit(close, high, low, atr, atr_pct, sec[0], sec[1],
                                             maker_cost_pct=maker, taker_cost_pct=taker,
                                             start=ts, end=te)
                    on, ou, sc = simule_limit(close, high, low, atr, atr_pct, sec[0], sec[1],
                                              maker_cost_pct=maker, taker_cost_pct=taker,
                                              start=ss, end=se)
                    tetik += sc["tetik"]
                    dolan += sc["dolan"]
                netler["egitim"].extend(en)
                netler["oos"].extend(on)
                ucretler["egitim"].extend(eu)
                ucretler["oos"].extend(ou)
        sonuc[mod] = {
            "egitim": p063.ozet_uyumlu(netler["egitim"], ucretler["egitim"]),
            "oos": p063.ozet_uyumlu(netler["oos"], ucretler["oos"]),
            "tetik": tetik if mod == "limit" else None,
            "dolan": dolan if mod == "limit" else None,
            "dolum_orani": (round(dolan / tetik, 4) if mod == "limit" and tetik else None),
        }
    return {"ucret": u, "sonuc": sonuc}


def main():
    import pandas as pd
    out = kosum()
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
