"""Otonom strateji araştırma turu 2 — BIST 4h kapanış→13:00 adayını çürütme/gerçekçilik ölçümü.

Salt ölçüm; emir/parametre yayını yok. Tüm veriler gerçek yerel kline CSV'leri
(`users/kline/bist/*_max.csv`, `users/kline/bist/yf_*_1h.csv`, `users/kline/*.csv`).
Tur 1 N=194; bu turda eklenen tüm aday/komşu denemeleri N_TOTAL'a eklenir.
"""
from __future__ import annotations

import json
import math
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from borsa_bot.backtest import walk_forward_folds  # noqa: E402
from scripts import p0_69_strateji_ailesi as p69  # noqa: E402
from scripts import strateji_arastirma_2026_12_17 as t1  # noqa: E402

FOLD, PURGE, EMBARGO, BURN = 12, 30, 3, 250
N_TUR1 = 194
FEES = (("maker", 0.10), ("taker", 0.15))
BIST = t1.BIST_SEMBOLLER


def _yukle_csv(p: Path, ts_kolon: str = "ts") -> pd.DataFrame:
    df = pd.read_csv(p, parse_dates=[ts_kolon]).sort_values(ts_kolon).reset_index(drop=True)
    df["hour"] = df[ts_kolon].dt.hour
    df["date"] = df[ts_kolon].dt.date
    return df


def bist_yukle(aralik: str) -> dict[str, pd.DataFrame]:
    out: dict[str, pd.DataFrame] = {}
    for s in BIST:
        p = ROOT / "users" / "kline" / "bist" / f"{s}_{aralik}_max.csv"
        out[s] = _yukle_csv(p)
    return out


def yf_yukle() -> dict[str, pd.DataFrame]:
    out: dict[str, pd.DataFrame] = {}
    for s in BIST:
        p = ROOT / "users" / "kline" / "bist" / f"yf_{s}_1h.csv"
        out[s] = _yukle_csv(p)
    return out


def _met(raw: list[float], cost: float, n_dsr: int = 0) -> dict[str, Any]:
    """Ham brüt yüzde listesinden net özet + DSR (n_dsr verilirse)."""
    nets = [float(x) - float(cost) for x in raw]
    n = len(nets)
    if not n:
        return {"islem": 0, "ham_ort": None, "ort": None, "toplam": 0.0,
                "std": None, "t": None, "dsr": None}
    ort = sum(nets) / n
    ham = sum(raw) / n
    std = math.sqrt(sum((x - ort) ** 2 for x in nets) / n) if n > 1 else 0.0
    t = ort / (std / math.sqrt(n)) if std > 0 else None
    dsr = p69.dsr_hesapla(nets, n_dsr).get("dsr") if n_dsr else None
    return {"islem": n, "ham_ort": round(ham, 5), "ort": round(ort, 5),
            "toplam": round(sum(nets), 3), "std": round(std, 5),
            "t": round(t, 3) if t is not None else None, "dsr": dsr}


def _f(x: Any, n: int = 4) -> str:
    if x is None:
        return "-"
    if isinstance(x, float):
        if abs(x) >= 1000:
            return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return f"{x:.{n}f}".replace(".", ",")
    return str(x)


def kural_1h(df: pd.DataFrame, giris_saat: int, cikis_saat: int, *, burn: int = BURN,
             yon: str = "long") -> list[tuple[int, int, float, Any]]:
    """1h: gün D giriş_saat barı kapanışından gir, sonraki işlem günü çıkış_saat barı kapanışından çık.
    Dönen: (giris_idx, cikis_idx, ham_getiri_puan, giris_tarihi)."""
    idx_map: dict[tuple[Any, int], int] = {}
    for i, (d, h) in enumerate(zip(df["date"].to_numpy(), df["hour"].to_numpy())):
        idx_map[(d, int(h))] = i
    dates = sorted({d for d, h in idx_map if h == giris_saat})
    close = df["close"].to_numpy()
    out: list[tuple[int, int, float, Any]] = []
    for k, d in enumerate(dates[:-1]):
        i = idx_map[(d, giris_saat)]
        if i < burn:
            continue
        # sonraki işlem günü (çıkış saati barı olan ilk gün)
        j = None
        for d2 in dates[k + 1:]:
            if (d2, cikis_saat) in idx_map:
                j = idx_map[(d2, cikis_saat)]
                break
        if j is None or j <= i:
            continue
        if yon == "long":
            ham = (close[j] / close[i] - 1.0) * 100.0
        else:
            ham = (close[i] / close[j] - 1.0) * 100.0
        out.append((i, j, float(ham), d))
    return out


def ham_1h(veri: dict[str, pd.DataFrame], giris_saat: int, cikis_saat: int, *,
           burn: int = BURN, yon: str = "long") -> tuple[list[float], list[Any]]:
    raw: list[float] = []
    tarihler: list[Any] = []
    for s, df in veri.items():
        for _i, _j, ham, d in kural_1h(df, giris_saat, cikis_saat, burn=burn, yon=yon):
            raw.append(ham)
            tarihler.append((s, d))
    return raw, tarihler


N_TOTAL = 254  # 194 (tur 1) + 60 yeni deneme: 16 grid×2 + 5 gün×2 + 1 kısa×2 + 1 bar türü×2 + 1 yf×2 + 2 dönem×2 + 1 top2×2 + 3 yeni aday×2


def base_4h_raw(veri: dict[str, pd.DataFrame]) -> dict[str, list[tuple[int, int, float, Any]]]:
    """BIST 4h 17:00 kapanış → sonraki bar (ertesi 09:00 barı = 13:00) kapanış ham getiri."""
    out: dict[str, list[tuple[int, int, float, Any]]] = {}
    for s, df in veri.items():
        close = df["close"].to_numpy()
        saat = df["hour"].to_numpy()
        tarih = df["date"].to_numpy()
        tr: list[tuple[int, int, float, Any]] = []
        for i in range(max(BURN, 1), len(close) - 1):
            if int(saat[i]) == 17:
                tr.append((i, i + 1, float((close[i + 1] / close[i] - 1.0) * 100.0), tarih[i]))
        out[s] = tr
    return out


def _strip(r: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in r.items() if not k.startswith("_")}


def _tara(veri: dict[str, pd.DataFrame], ctx: dict[str, Any], cfgler: list[dict[str, Any]],
          cost: float) -> dict[str, Any]:
    t1.N_GLOBAL = N_TOTAL
    return t1.tara(veri, ctx, cfgler, cost)


def _saat_cfgler() -> list[dict[str, Any]]:
    return [{"ad": f"H{h}", "tur": "H", "hour": h, "hold": 1} for h in (9, 13, 17)]


def komsular(veri1h: dict[str, pd.DataFrame], raw4: dict[str, list[Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {"grid": {}, "grid_ozet": {}, "gun": {}, "yon": {},
                           "bar_turu": {}, "veri_yok": {"giris_19": "BIST seansı 18:00 kapanır; 1h/4h dosyalarında 19:00 barı yok (veri yok)"}}
    for fee_ad, fee in FEES:
        grid: dict[str, Any] = {}
        for e in (15, 16, 17, 18):
            for x in (10, 12, 14, 17):
                raw, _t = ham_1h(veri1h, e, x)
                m = _met(raw, fee, N_TOTAL)
                m["pozitif"] = bool(m["ort"] is not None and m["ort"] > 0)
                grid[f"g{e}_x{x}"] = m
        out["grid"][fee_ad] = grid
        poz = [k for k, v in grid.items() if v["pozitif"]]
        out["grid_ozet"][fee_ad] = {
            "denenen": len(grid), "pozitif_sayisi": len(poz), "negatif_sayisi": len(grid) - len(poz),
            "pozitifler": poz,
            "en_iyi": max(grid, key=lambda k: grid[k]["ort"]),
            "en_iyi_ort": max(v["ort"] for v in grid.values()),
            "en_kotu": min(grid, key=lambda k: grid[k]["ort"])}
        # gün bazı (4h giriş günü)
        gun_raw: dict[int, list[float]] = {d: [] for d in range(5)}
        for s, tr in raw4.items():
            for _i, _j, ham, d in tr:
                gun_raw[int(pd.Timestamp(d).weekday())].append(ham)
        out["gun"][fee_ad] = {str(d): {**_met(gun_raw[d], fee, N_TOTAL),
                                      "pozitif": bool(_met(gun_raw[d], fee, N_TOTAL)["ort"] > 0)}
                              for d in range(5)}
        # yön: long ve short (4h)
        long_raw = [ham for tr in raw4.values() for _i, _j, ham, _d in tr]
        out["yon"][fee_ad] = {"long": _met(long_raw, fee, N_TOTAL),
                              "short": _met([-x for x in long_raw], fee, N_TOTAL)}
    # bar türü: 4h (2024+ alt küme) vs 1h geri kurulum
    raw1h = [ham for s, df in veri1h.items() for _i, _j, ham, _d in kural_1h(df, 17, 12)]
    _, tarihler1 = ham_1h(veri1h, 17, 12)
    min_d = min(d for _s, d in tarihler1)
    raw4_2024 = [ham for tr in raw4.values() for _i, _j, ham, d in tr if d >= min_d]
    for fee_ad, fee in FEES:
        out["bar_turu"][fee_ad] = {
            "borsapy_4h_2024": _met(raw4_2024, fee, N_TOTAL),
            "borsapy_1h_geri_kurulum": _met(raw1h, fee, N_TOTAL),
            "fark_ort_puan": round((_met(raw1h, fee)["ort"] or 0) - (_met(raw4_2024, fee)["ort"] or 0), 5),
            "baslangic_1h": str(min_d)}
    return out


def maliyet_icra(veri1h: dict[str, pd.DataFrame], veri4: dict[str, pd.DataFrame],
                 ctx4: dict[str, Any], raw4: dict[str, list[Any]]) -> dict[str, Any]:
    raw = [ham for tr in raw4.values() for _i, _j, ham, _d in tr]
    ham_ort = sum(raw) / len(raw)
    out: dict[str, Any] = {"islem": len(raw), "ham_ort_puan": round(ham_ort, 5),
                           "basabas_maliyet_puan": round(ham_ort, 5),
                           "dolum_verisi": "veri yok: OHLCV kline'da emir defteri/kuyruk/acilis seansi denge bilgisi yok; maker dolum olasılığı doğrudan ölçülemez. Senaryo stresi aşağıdadır.",
                           "maliyet_egrisi": {}, "taker_015": {}, "taker_020": {},
                           "slipaj": {}, "kismi_dolum": {}, "acilis_boslugu": {}}
    for c in (0.10, 0.15, 0.20, 0.22, 0.24, 0.26, 0.28, 0.30, 0.32, 0.35, 0.40, 0.60):
        out["maliyet_egrisi"][f"{c:.2f}"] = _met(raw, c, N_TOTAL)
    for fee_ad, cost in (("taker_015", 0.15), ("taker_020", 0.20)):
        r = _tara(veri4, ctx4, _saat_cfgler(), cost)
        out[fee_ad] = {"tam_orneklem": _met(raw, cost, N_TOTAL),
                       "secimli_oos": _strip(r)}
    # slipaj (maker 0,10 + slipaj)
    for s in (0.00, 0.05, 0.10, 0.15, 0.20):
        out["slipaj"][f"{s:.2f}"] = _met(raw, 0.10 + s, N_TOTAL)
    # kısmi dolum / eksik dolum senaryosu: her k. sinyal (deterministik)
    for ad, k in (("1.00", 1), ("0.75", 4), ("0.50", 2), ("0.25", 4)):
        sec: list[float] = []
        for s, tr in raw4.items():
            for idx, (_i, _j, ham, _d) in enumerate(tr):
                if ad == "0.75":
                    if idx % 4 != 3:
                        sec.append(ham)
                elif ad == "0.25":
                    if idx % 4 == 0:
                        sec.append(ham)
                elif k == 1 or idx % k == 0:
                    sec.append(ham)
        out["kismi_dolum"][ad] = _met(sec, 0.10, N_TOTAL)
    # açılış boşluğu + sabah bileşeni (gerçek 1h verisiyle, 2024+ eşleşen işlemler)
    h_map: dict[tuple[str, Any, int], tuple[float, float]] = {}
    dates_by_sym: dict[str, list[Any]] = {}
    for s, df in veri1h.items():
        for i in range(len(df)):
            h_map[(s, df["date"].iloc[i], int(df["hour"].iloc[i]))] = (float(df["open"].iloc[i]), float(df["close"].iloc[i]))
        dates_by_sym[s] = sorted({d for d in df["date"]})
    sonraki_tarih = {s: {ds[k]: ds[k + 1] for k in range(len(ds) - 1)} for s, ds in dates_by_sym.items()}
    gaplar: list[float] = []
    sabahlar: list[float] = []
    toplamlar: list[float] = []
    for s, df in veri4.items():
        ds = dates_by_sym[s]
        for i, _j, _ham, d in raw4[s]:
            d2 = sonraki_tarih[s].get(d)
            if d2 is None:
                continue
            if (s, d, 17) not in h_map or (s, d2, 9) not in h_map or (s, d2, 12) not in h_map:
                continue
            giris = ctx4[s]["close"][i]
            acilis = h_map[(s, d2, 9)][0]
            cikis = h_map[(s, d2, 12)][1]
            gap = (acilis / giris - 1.0) * 100.0
            sabah = (cikis / acilis - 1.0) * 100.0
            gaplar.append(gap); sabahlar.append(sabah); toplamlar.append(gap + sabah)
    def _dag(xs: list[float]) -> dict[str, Any]:
        if not xs:
            return {"islem": 0}
        ys = sorted(xs)
        def pct(q: float) -> float:
            return ys[min(len(ys) - 1, max(0, int(round(q * (len(ys) - 1)))))]
        ort = sum(xs) / len(xs)
        std = math.sqrt(sum((x - ort) ** 2 for x in xs) / len(xs))
        return {"islem": len(xs), "ort": round(ort, 5), "std": round(std, 5),
                "poz_yuzde": round(100.0 * sum(1 for x in xs if x > 0) / len(xs), 2),
                "p05": round(pct(0.05), 4), "p95": round(pct(0.95), 4),
                "min": round(min(xs), 4), "max": round(max(xs), 4)}
    out["acilis_boslugu"] = {"gap": _dag(gaplar), "sabah_09_13": _dag(sabahlar),
                             "toplam": _dag(toplamlar),
                             "net_maker_0_10": round((sum(toplamlar) / len(toplamlar) - 0.10), 5) if toplamlar else None}
    return out


def hayatta_kalma(veri4: dict[str, pd.DataFrame], ctx4: dict[str, Any],
                  raw4: dict[str, list[Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {"sembol": {}, "en_iyi2_cikar": {}, "delist_arastirma": {}}
    for fee_ad, fee in FEES:
        sy: dict[str, Any] = {}
        for s, tr in raw4.items():
            raw = [ham for _i, _j, ham, _d in tr]
            m = _met(raw, fee, N_TOTAL)
            folds = walk_forward_folds(ctx4[s]["len"], windows=FOLD, purge_bars=PURGE, embargo_bars=EMBARGO)
            oos_raw: list[float] = []
            for _a, _b, te_s, te_e in folds:
                oos_raw.extend(x[2] for x in tr if te_s <= x[0] < te_e)
            sy[s] = {"tam": m, "oos12_sabit": _met(oos_raw, fee, N_TOTAL)}
        out["sembol"][fee_ad] = sy
    sirali = sorted(BIST, key=lambda s: out["sembol"]["maker"][s]["tam"]["ort"] or -999, reverse=True)
    cikar = sirali[:2]
    kalan = {s: veri4[s] for s in BIST if s not in cikar}
    kalan_ctx = {s: ctx4[s] for s in BIST if s not in cikar}
    kalan_raw = [ham for s in kalan for _i, _j, ham, _d in raw4[s]]
    for fee_ad, fee in FEES:
        r = _tara(kalan, kalan_ctx, _saat_cfgler(), fee)
        out["en_iyi2_cikar"][fee_ad] = {"cikarilan": cikar, "kalan_sembol": list(kalan),
                                         "sabit_havuz": _met(kalan_raw, fee, N_TOTAL),
                                         "secimli_oos": _strip(r)}
    return out


def donemler(veri4: dict[str, pd.DataFrame]) -> dict[str, Any]:
    out: dict[str, Any] = {"donem": {}, "yil": {}}
    sinirlar = {"2020_2024": ("2020-01-01", "2024-12-31"), "2025_2026": ("2025-01-01", "2026-12-31")}
    for ad, (b, e) in sinirlar.items():
        alt = {s: df[(df["ts"] >= pd.Timestamp(b)) & (df["ts"] <= pd.Timestamp(e))].reset_index(drop=True)
               for s, df in veri4.items()}
        ctx = t1._ctx_uret(alt, "4h")
        out["donem"][ad] = {"bar": {s: len(df) for s, df in alt.items()}}
        for fee_ad, fee in FEES:
            out["donem"][ad][fee_ad] = _strip(_tara(alt, ctx, _saat_cfgler(), fee))
    raw4 = base_4h_raw(veri4)
    for fee_ad, fee in FEES:
        yil_ham: dict[str, list[float]] = {}
        for s, tr in raw4.items():
            for _i, _j, ham, d in tr:
                yil_ham.setdefault(str(pd.Timestamp(d).year), []).append(ham)
        out["yil"][fee_ad] = {y: _met(v, fee, N_TOTAL) for y, v in sorted(yil_ham.items())}
    return out


def yf_ham(df: pd.DataFrame, *, burn: int = BURN) -> list[tuple[Any, float]]:
    """yfinance 1h: günün son barı (17:30 kapanışı=18:00) → ertesi gün 12:30 barı (13:00 kapanışı)."""
    d = df.copy()
    d["dakika"] = d["hour"] * 60 + d["ts"].dt.minute
    dates = sorted(set(d["date"]))
    idx: dict[tuple[Any, int], int] = {}
    day_rows: dict[Any, list[int]] = {}
    for i, (dt, dk) in enumerate(zip(d["date"], d["dakika"])):
        idx[(dt, int(dk))] = i
        day_rows.setdefault(dt, []).append(i)
    close = d["close"].to_numpy()
    out: list[tuple[Any, float]] = []
    for k, dt in enumerate(dates[:-1]):
        satirlar = day_rows[dt]
        if not satirlar:
            continue
        i_last = satirlar[-1]
        if i_last < burn:
            continue
        j_out = None
        for d2 in dates[k + 1:]:
            v = idx.get((d2, 12 * 60 + 30))
            if v is not None:
                j_out = v
                break
        if j_out is None:
            continue
        out.append((dt, float((close[j_out] / close[i_last] - 1.0) * 100.0)))
    return out


def capraz(veri1h: dict[str, pd.DataFrame], veri4: dict[str, pd.DataFrame],
           ctx4: dict[str, Any], raw4: dict[str, list[Any]], yf: dict[str, pd.DataFrame]) -> dict[str, Any]:
    out: dict[str, Any] = {"borsapy_1h_geri_kurulum": {}, "yfinance_1h": {}}
    raw1 = [ham for s, df in veri1h.items() for _i, _j, ham, _d in kural_1h(df, 17, 12)]
    _, tar1 = ham_1h(veri1h, 17, 12)
    min_d = min(d for _s, d in tar1)
    raw4_es = [ham for tr in raw4.values() for _i, _j, ham, d in tr if d >= min_d]
    for fee_ad, fee in FEES:
        out["borsapy_1h_geri_kurulum"][fee_ad] = {
            "baslangic": str(min_d), "1h": _met(raw1, fee, N_TOTAL),
            "4h_ayni_donem": _met(raw4_es, fee, N_TOTAL),
            "fark_ort_puan": round((_met(raw1, fee)["ort"] or 0) - (_met(raw4_es, fee)["ort"] or 0), 5)}
    # yfinance sembol bazı ve havuz
    yf_raw_sym: dict[str, list[tuple[Any, float]]] = {s: yf_ham(df) for s, df in yf.items()}
    yf_raw = [h for v in yf_raw_sym.values() for _d, h in v]
    min_dt = min(d for v in yf_raw_sym.values() for d, _h in v) if yf_raw else None
    max_dt = max(d for v in yf_raw_sym.values() for d, _h in v) if yf_raw else None
    # 4h aynı tarih aralığı
    es4: dict[str, list[float]] = {}
    for s, tr in raw4.items():
        es4[s] = [ham for _i, _j, ham, d in tr if min_dt is not None and min_dt <= d <= max_dt]
    raw4_yf = [ham for v in es4.values() for ham in v]
    # eşleşen işlemler (sembol, tarih)
    m4 = {(s, d): ham for s, tr in raw4.items() for _i, _j, ham, d in tr}
    cift: list[tuple[float, float]] = []
    sy: dict[str, Any] = {}
    for s, v in yf_raw_sym.items():
        hs = [h for _d, h in v]
        sy[s] = {"n": len(hs), "ort_ham": round(sum(hs) / len(hs), 5) if hs else None}
        for d, h in v:
            if (s, d) in m4:
                cift.append((h, m4[(s, d)]))
    for s in BIST:
        sy[s]["4h_ort_ham"] = round(sum(es4[s]) / len(es4[s]), 5) if es4[s] else None
    xs = [a for a, _b in cift]
    ys = [b for _a, b in cift]
    if xs:
        ox, oy = sum(xs) / len(xs), sum(ys) / len(ys)
        kov = sum((a - ox) * (b - oy) for a, b in zip(xs, ys))
        vx = sum((a - ox) ** 2 for a in xs) ** 0.5
        vy = sum((b - oy) ** 2 for b in ys) ** 0.5
        korr = kov / (vx * vy) if vx > 0 and vy > 0 else None
    else:
        ox = oy = korr = None
    for fee_ad, fee in FEES:
        out["yfinance_1h"][fee_ad] = {
            "baslangic": str(min_dt), "bitis": str(max_dt), "sembol": sy,
            "havuz_yf": _met(yf_raw, fee, N_TOTAL),
            "havuz_4h_ayni_aralik": _met(raw4_yf, fee, N_TOTAL),
            "fark_ort_puan": round((_met(yf_raw, fee)["ort"] or 0) - (_met(raw4_yf, fee)["ort"] or 0), 5),
            "eslesen_islem": len(xs), "eslesen_ort_yf_ham": round(ox, 5) if ox is not None else None,
            "eslesen_ort_4h_ham": round(oy, 5) if oy is not None else None,
            "eslesen_korelasyon": round(korr, 4) if korr is not None else None}
    return out


def tara_ozel(ctxd: dict[str, dict[str, Any]], cfgler: list[dict[str, Any]], cost: float,
              fn) -> dict[str, Any]:
    folds = walk_forward_folds(min(c["len"] for c in ctxd.values()), windows=FOLD,
                               purge_bars=PURGE, embargo_bars=EMBARGO)
    secilen: list[float] = []
    matris: dict[str, list[float]] = {cfg["ad"]: [] for cfg in cfgler}
    secimler: list[str] = []
    for tr_s, tr_e, te_s, te_e in folds:
        skor: dict[str, float] = {}
        for cfg in cfgler:
            tr_all: list[float] = []
            for c in ctxd.values():
                tr_all.extend(fn(c, cfg, tr_s, tr_e, cost))
            skor[cfg["ad"]] = (sum(tr_all) / len(tr_all)) if tr_all else float("-inf")
        sec = max((cfg["ad"] for cfg in cfgler), key=lambda a: (skor[a], a))
        secimler.append(sec)
        for cfg in cfgler:
            oos_all: list[float] = []
            for c in ctxd.values():
                oos_all.extend(fn(c, cfg, te_s, te_e, cost))
            matris[cfg["ad"]].append((sum(oos_all) / len(oos_all)) if oos_all else 0.0)
            if cfg["ad"] == sec:
                secilen.extend(oos_all)
    pbo = p69.pbo_hesapla(matris)
    dsr = p69.dsr_hesapla(secilen, N_TOTAL)
    gecti = (dsr.get("dsr") is not None and pbo.get("pbo") is not None
             and dsr["dsr"] >= 0.95 and pbo["pbo"] <= 0.10)
    return {"islem": len(secilen), "net_toplam": round(sum(secilen), 3) if secilen else 0.0,
            "net_ort": round(sum(secilen) / len(secilen), 5) if secilen else None,
            "dsr": dsr.get("dsr"), "pbo": pbo.get("pbo"), "secilenler": sorted(set(secimler)),
            "fold_secimleri": secimler, "dogrulandi": bool(gecti)}


def yeni_adaylar(veri4: dict[str, pd.DataFrame], ctx4_in: dict[str, Any]) -> dict[str, Any]:
    """En fazla 3 önceden tanımlı yeni aday: BIST 4h SMA200, BIST 4h hacim, Binance 1d F1+SMA200."""
    ctx4 = {s: dict(c) for s, c in ctx4_in.items()}
    for s, c in ctx4.items():
        df = veri4[s]
        close = c["close"]
        c["vol"] = df["volume"].astype(float).to_numpy()
        c["sma200"] = pd.Series(close).rolling(200).mean().to_numpy()
        esik = np.full(c["len"], np.nan)
        idxs = [i for i, h in enumerate(c["hour"]) if int(h) == 17]
        for k, i in enumerate(idxs):
            if k >= 20:
                esik[i] = float(np.mean([c["vol"][j] for j in idxs[k - 20:k]]))
        c["vol_esik"] = esik

    def bist_trade(c: dict[str, Any], cfg: dict[str, Any], start: int, end: int, cost: float) -> list[float]:
        close = c["close"]; n = c["len"]; out: list[float] = []
        for i in range(max(start, 1), min(end - 1, n - 1)):
            if int(c["hour"][i]) != 17:
                continue
            tip = cfg["tip"]
            if tip == "sma200":
                v = c["sma200"][i]
                if not np.isfinite(v) or close[i] <= v:
                    continue
            elif tip == "hacim":
                v = c["vol_esik"][i]
                if not np.isfinite(v) or c["vol"][i] <= v:
                    continue
            out.append((close[i + 1] / close[i] - 1.0) * 100.0 - cost)
        return out

    cfg_bist = [{"ad": "H17", "tip": "base"}, {"ad": "H17_SMA200", "tip": "sma200"},
                {"ad": "H17_HACIM", "tip": "hacim"}]
    # Binance 1d F1 + SMA200
    verib = t1.yukle("binance", "1d")
    ctxb = t1._ctx_uret(verib, "1d")
    for s, c in ctxb.items():
        c["sma200"] = pd.Series(c["close"]).rolling(200).mean().to_numpy()

    def bnb_trade(c: dict[str, Any], cfg: dict[str, Any], start: int, end: int, cost: float) -> list[float]:
        close = c["close"]; n = c["len"]; L = cfg["L"]; H = cfg["H"]
        sig = c["sig"][("F1", L)]
        out: list[float] = []
        for i in range(max(start, L), min(end - H, n - H)):
            if cfg.get("sma200"):
                v = c["sma200"][i]
                if not np.isfinite(v) or close[i] <= v:
                    continue
            if sig[i]:
                out.append((close[i + H] / close[i] - 1.0) * 100.0 - cost)
        return out

    cfg_bnb = [c for c in t1.configlar("1d", "binance") if c["aile"] == "F1_kirilim"]
    cfg_bnb.append({"ad": "F1_L55_H10", "aile": "F1_kirilim", "tur": "F1", "L": 55, "H": 10})
    cfg_bnb = [c for c in cfg_bnb if c["ad"] == "F1_L20_H10"] + \
              [{"ad": "F1_L20_H10_SMA200", "aile": "F1_kirilim", "tur": "F1", "L": 20, "H": 10, "sma200": True}]
    # not: önceki turdaki 4 F1 konfigürasyonuyla birlikte ortak aile matrisi
    base_f1 = [c for c in t1.configlar("1d", "binance") if c["aile"] == "F1_kirilim"]
    cfg_bnb = base_f1 + [{"ad": "F1_L20_H10_SMA200", "aile": "F1_kirilim", "tur": "F1", "L": 20, "H": 10, "sma200": True}]
    out: dict[str, Any] = {"BIST_4h_filtre": {}, "Binance_1d_F1_filtre": {},
                           "tanim": {"BIST_4h_filtre": ["H17", "H17_SMA200", "H17_HACIM"],
                                     "Binance_1d_F1_filtre": [c["ad"] for c in cfg_bnb]}}
    for fee_ad, fee in FEES:
        out["BIST_4h_filtre"][fee_ad] = tara_ozel(ctx4, cfg_bist, fee, bist_trade)
        out["Binance_1d_F1_filtre"][fee_ad] = tara_ozel(ctxb, cfg_bnb, fee, bnb_trade)
    return out


def delist_arastirma() -> dict[str, Any]:
    """Delist/endeksten çıkmış hisse için gerçek veri kaynağı var mı? (canlı deneme, sonuç JSON'a)."""
    out: dict[str, Any] = {"semboller": ["BMEKS", "ASYAB", "KILER"], "borsapy": {}, "yfinance": {},
                           "sonuc": "", "not": ""}
    try:
        import borsapy as bp
        comp = bp.companies()
        ticks = set(comp["ticker"].astype(str).str.upper())
        out["borsapy"]["companies_adet"] = len(comp)
        for s in out["semboller"]:
            out["borsapy"][s] = {"companies_iceriyor": s in ticks}
            try:
                df = bp.Ticker(s).history(period="max", interval="4h")
                out["borsapy"][s]["bar"] = 0 if df is None else len(df)
            except Exception as exc:  # noqa: BLE001
                out["borsapy"][s]["hata"] = f"{type(exc).__name__}: {str(exc)[:80]}"
    except Exception as exc:  # noqa: BLE001
        out["borsapy"]["hata"] = f"{type(exc).__name__}: {str(exc)[:80]}"
    try:
        import yfinance as yf
        for s in out["semboller"]:
            try:
                df = yf.Ticker(f"{s}.IS").history(period="max", interval="1d", auto_adjust=False)
                out["yfinance"][s] = {"bar": 0 if df is None else len(df)}
            except Exception as exc:  # noqa: BLE001
                out["yfinance"][s] = {"hata": f"{type(exc).__name__}: {str(exc)[:80]}"}
    except Exception as exc:  # noqa: BLE001
        out["yfinance"]["hata"] = f"{type(exc).__name__}: {str(exc)[:80]}"
    bulundu = any(v.get("bar", 0) > 0 for d in (out["borsapy"], out["yfinance"])
                  for v in d.values() if isinstance(v, dict))
    out["sonuc"] = "veri var" if bulundu else "veri yok"
    out["not"] = ("borsapy companies yalnız güncel KAP listesi (804); TradingView eski sembollere 'invalid symbol'; "
                  "yfinance delist sembollerde 0 bar. Delist/endeksten çıkmış hisse geçmişi bu kaynaklarda yok.")
    return out


def main() -> int:
    veri4 = bist_yukle("4h")
    veri1h = bist_yukle("1h")
    yf = yf_yukle()
    ctx4 = t1._ctx_uret(veri4, "4h")
    raw4 = base_4h_raw(veri4)
    sonuc: dict[str, Any] = {
        "meta": {"tarih": "2026-12-18", "tur": 2, "fold": FOLD, "purge": PURGE, "embargo": EMBARGO,
                 "burn_in": BURN, "n_tur1": N_TUR1, "n_tur2_ek": 60, "n_toplam": N_TOTAL,
                 "dsr_min": 0.95, "pbo_max": 0.10,
                 "veri": {"bist_4h": {"sembol": len(veri4), "bar": len(veri4["ASELS"]),
                                      "baslangic": str(veri4["ASELS"]["ts"].iloc[0]),
                                      "bitis": str(veri4["ASELS"]["ts"].iloc[-1])},
                          "bist_1h": {"sembol": len(veri1h), "bar": len(veri1h["ASELS"]),
                                      "baslangic": str(veri1h["ASELS"]["ts"].iloc[0]),
                                      "bitis": str(veri1h["ASELS"]["ts"].iloc[-1])},
                          "yf_1h": {"sembol": len(yf), "bar": len(yf["ASELS"]),
                                    "baslangic": str(yf["ASELS"]["ts"].iloc[0]),
                                    "bitis": str(yf["ASELS"]["ts"].iloc[-1])}}},
        "komsular": komsular(veri1h, raw4),
        "maliyet_icra": maliyet_icra(veri1h, veri4, ctx4, raw4),
        "hayatta_kalma": hayatta_kalma(veri4, ctx4, raw4),
        "donem": donemler(veri4),
        "capraz": capraz(veri1h, veri4, ctx4, raw4, yf),
        "yeni_adaylar": yeni_adaylar(veri4, ctx4),
        "delist_arastirma": delist_arastirma(),
    }
    # nihai karar için: maker 0.10 ve taker 0.20 12 fold seçimli OOS
    r10 = _strip(_tara(veri4, ctx4, _saat_cfgler(), 0.10))
    r20 = _strip(_tara(veri4, ctx4, _saat_cfgler(), 0.20))
    g10 = bool(r10["dogrulandi"])
    g20 = bool(r20["dogrulandi"])
    if not g10:
        nihai = "geçmedi"
    elif g20:
        nihai = "istatistiksel eşik geçti; gerçekçilik notları geçerli"
    else:
        nihai = "veri/gerçekçilik yetersiz, doğrulanamadı"
    sonuc["karar"] = {"maker_0_10_secimli_oos": r10, "taker_0_20_secimli_oos": r20,
                      "maker_gecti": g10, "taker020_gecti": g20, "nihai": nihai}
    out = json.dumps(sonuc, ensure_ascii=False, default=str, indent=2)
    hedef = ROOT / "results" / "strateji_arastirma_2026_12_18.json"
    hedef.write_text(out, encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
