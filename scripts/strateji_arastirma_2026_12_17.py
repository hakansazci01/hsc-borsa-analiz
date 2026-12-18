"""Otonom strateji araştırma turu 1 — salt ölçüm (yeni özellik/emir yok).

Önceden tanımlı az sayıda aday kuralı gerçek kline verisinde 12 fold
walk-forward (purge 30, embargo 3) ile ölçer; DSR/PBO `scripts/p0_69_strateji_ailesi.py`
sarmalları (`ui/edge_senkron.deflated_sharpe` / `cscv_pbo`) ile hesaplanır.
Eşik değişmez: DSR>=0.95 VE PBO<=0.10. Çoklu test düzeltmesi N_TOPLAM (tüm
veri kümesi × aday × ücret denemeleri) ile yapılır ve raporda açıktır.
Veri: yalnız yerel gerçek CSV'ler (`users/kline/`, `users/kline/bist/`).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from borsa_bot.backtest import walk_forward_folds  # noqa: E402
from scripts import ilk_parametre_yayinla as p026  # noqa: E402
from scripts import p0_69_strateji_ailesi as p69  # noqa: E402
from scripts.p0_77_hacim_filtresi import BIST_SEMBOLLER, SEMBOLLER  # noqa: E402

FOLD, PURGE, EMBARGO = 12, 30, 3
DILIMLER = ("gece", "sabah", "ogle", "aksam")
FEES = (("maker", 0.10), ("taker", 0.15))
DSR_MIN, PBO_MAX = 0.95, 0.10
BURN_IN = 250


def dilim(saat: int) -> str:
    return "gece" if saat < 6 else ("sabah" if saat < 12 else ("ogle" if saat < 18 else "aksam"))


def yukle(kaynak: str, aralik: str) -> dict[str, pd.DataFrame]:
    syms = BIST_SEMBOLLER if kaynak == "bist" else SEMBOLLER
    out: dict[str, pd.DataFrame] = {}
    for s in syms:
        p = (ROOT / "users" / "kline" / "bist" / f"{s}_{aralik}_max.csv") if kaynak == "bist" \
            else (ROOT / "users" / "kline" / f"{s}_{aralik}.csv")
        if not p.exists():
            continue
        df = pd.read_csv(p, parse_dates=["ts"]).sort_values("ts").reset_index(drop=True)
        df["hour"] = df["ts"].dt.hour
        out[s] = df
    return out


def _ctx_uret(veri: dict[str, pd.DataFrame], aralik: str) -> dict[str, dict[str, Any]]:
    ctx: dict[str, dict[str, Any]] = {}
    for s, df in veri.items():
        close = df["close"].astype(float).to_numpy()
        yuksek = df.copy()
        yuksek["High"], yuksek["Low"], yuksek["Close"] = yuksek["high"], yuksek["low"], yuksek["close"]
        atr = p026._atr(yuksek)
        with np.errstate(divide="ignore", invalid="ignore"):
            atr_pct = np.where(close > 0, atr / close * 100.0, np.nan)
        saatler = df["hour"].to_numpy()
        c: dict[str, Any] = {"close": close, "atr": atr, "atr_pct": atr_pct,
                             "hour": saatler, "len": len(close), "sig": {}}
        for L in (20, 55):
            c["sig"][("F1", L)] = (pd.Series(close).shift(1).rolling(L).max().to_numpy() < close)
        for ma in ((20, 100), (50, 200)):
            c["sig"][("F2", ma)] = p69.trend_sinyalleri(close, ma[0], ma[1])
        for d in DILIMLER:
            c["sig"][("F4", d)] = np.array([dilim(int(x)) == d for x in saatler])
        for h in range(9, 19):
            c["sig"][("H", h)] = (saatler == h)
        ctx[s] = c
    return ctx


def configlar(aralik: str, kaynak: str = "binance") -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for L in (20, 55):
        for H in (5, 10):
            out.append({"ad": f"F1_kirilim_L{L}_H{H}", "aile": "F1_kirilim", "tur": "F1", "L": L, "H": H})
    for ma in ((20, 100), (50, 200)):
        for mult in (2.0, 3.0):
            out.append({"ad": f"F2_trend_MA{ma[0]}_{ma[1]}_ATR{mult}", "aile": "F2_trend",
                        "tur": "F2", "ma": ma, "mult": mult})
    for M in (5, 20):
        for reg in ("dusuk", "yuksek"):
            out.append({"ad": f"F3_vol_mom_M{M}_{reg}", "aile": "F3_vol_mom", "tur": "F3",
                        "M": M, "reg": reg})
    if aralik == "1h" or (aralik == "4h" and kaynak != "bist"):
        for d in DILIMLER:
            out.append({"ad": f"F4_dilim_{d}", "aile": "F4_dilim", "tur": "F4", "dilim": d})
    return out


def islemler(c: dict[str, Any], cfg: dict[str, Any], start: int, end: int,
             cost: float, *, thr: float | None = None) -> list[float]:
    close = c["close"]
    n = c["len"]
    end = min(int(end), n)
    start = max(int(start), 0)
    if end - start < 3:
        return []
    tur = cfg["tur"]
    if tur == "F1":
        L, H = cfg["L"], cfg["H"]
        sig = c["sig"][("F1", L)]
        out = []
        for i in range(max(start, L), min(end - H, n - H)):
            if sig[i]:
                out.append((close[i + H] / close[i] - 1.0) * 100.0 - cost)
        return out
    if tur == "F2":
        return p69.simule_trend(close, c["atr"], c["sig"][("F2", cfg["ma"])], cfg["mult"],
                                cost_pct=cost, start=start, end=end)
    if tur == "F3":
        M = cfg["M"]
        atr_pct = c["atr_pct"]
        t = float(thr) if thr is not None else float(np.nanmedian(atr_pct[start:end]))
        out = []
        for i in range(max(start, M), min(end - 1, n - 1)):
            if close[i] > close[i - M]:
                v = atr_pct[i]
                if np.isfinite(v) and ((v <= t) if cfg["reg"] == "dusuk" else (v > t)):
                    out.append((close[i + 1] / close[i] - 1.0) * 100.0 - cost)
        return out
    if tur == "F4":
        sig = c["sig"][("F4", cfg["dilim"])]
        out = []
        for i in range(max(start, 1), min(end - 1, n - 1)):
            if sig[i]:
                out.append((close[i + 1] / close[i] - 1.0) * 100.0 - cost)
        return out
    if tur == "H":
        sig = c["sig"][("H", cfg["hour"])]
        H = int(cfg.get("hold", 1))
        out = []
        for i in range(max(start, 1), min(end - H, n - H)):
            if sig[i]:
                out.append((close[i + H] / close[i] - 1.0) * 100.0 - cost)
        return out
    raise ValueError(tur)


N_GLOBAL = 194  # 84 aday×veri kümesi × 2 ücret + (10+3) saat komşusu × 2 ücret (çoklu test N)


def tara(veri: dict[str, pd.DataFrame], ctx: dict[str, dict[str, Any]],
         configs: list[dict[str, Any]], cost: float) -> dict[str, Any]:
    """12 fold walk-forward: eğitimde en iyi konfigürasyon seçilir, OOS'ta ölçülür."""
    folds = walk_forward_folds(min(c["len"] for c in ctx.values()), windows=FOLD,
                               purge_bars=PURGE, embargo_bars=EMBARGO)
    secilen: list[float] = []
    oos_fix: dict[str, list[float]] = {cfg["ad"]: [] for cfg in configs}
    matris: dict[str, list[float]] = {cfg["ad"]: [] for cfg in configs}
    secimler: list[str] = []
    for tr_s, tr_e, te_s, te_e in folds:
        skor: dict[str, float] = {}
        thr_map: dict[str, dict[str, float]] = {}
        for cfg in configs:
            tr_all: list[float] = []
            for s, c in ctx.items():
                if cfg["tur"] == "F3":
                    thr_map.setdefault(cfg["ad"], {})[s] = float(np.nanmedian(c["atr_pct"][tr_s:tr_e]))
                    tr_all.extend(islemler(c, cfg, tr_s, tr_e, cost, thr=thr_map[cfg["ad"]][s]))
                else:
                    tr_all.extend(islemler(c, cfg, tr_s, tr_e, cost))
            skor[cfg["ad"]] = (sum(tr_all) / len(tr_all)) if tr_all else float("-inf")
        sec = max(cfg["ad"] for cfg in configs[:1])
        sec = max((cfg["ad"] for cfg in configs), key=lambda a: (skor[a], a))
        secimler.append(sec)
        for cfg in configs:
            oos_all: list[float] = []
            for s, c in ctx.items():
                if cfg["tur"] == "F3":
                    oos_all.extend(islemler(c, cfg, te_s, te_e, cost, thr=thr_map[cfg["ad"]][s]))
                else:
                    oos_all.extend(islemler(c, cfg, te_s, te_e, cost))
            matris[cfg["ad"]].append((sum(oos_all) / len(oos_all)) if oos_all else 0.0)
            oos_fix[cfg["ad"]].extend(oos_all)
            if cfg["ad"] == sec:
                secilen.extend(oos_all)
    d_local = p69.dsr_hesapla(secilen, len(configs))
    d_global = p69.dsr_hesapla(secilen, N_GLOBAL)
    pbo = p69.pbo_hesapla(matris)
    dsr_g = d_global.get("dsr")
    pbo_v = pbo.get("pbo")
    gecti = (dsr_g is not None and pbo_v is not None
             and float(dsr_g) >= DSR_MIN and float(pbo_v) <= PBO_MAX)
    adaylar: dict[str, Any] = {}
    for ad, nets in oos_fix.items():
        oz = _ozet(nets)
        oz["dsr"] = p69.dsr_hesapla(nets, N_GLOBAL).get("dsr")
        adaylar[ad] = oz
    return {"islem": len(secilen),
            "net_toplam": round(sum(secilen), 4) if secilen else 0.0,
            "net_ort": round(sum(secilen) / len(secilen), 5) if secilen else None,
            "fold": len(folds), "dsr_local": d_local.get("dsr"), "n_local": len(configs),
            "dsr": dsr_g, "dsr_neden": d_global.get("neden"), "n_global": N_GLOBAL,
            "pbo": pbo_v, "pbo_neden": pbo.get("neden"),
            "secilenler": sorted(set(secimler)), "fold_secimleri": secimler,
            "adaylar": adaylar, "dogrulandi": bool(gecti),
            "_matris": matris, "_secilen_islemler": secilen}


def _ozet(nets: list[float]) -> dict[str, Any]:
    n = len(nets)
    if not n:
        return {"islem": 0, "ort": None, "toplam": 0.0, "std": None}
    ort = sum(nets) / n
    std = math.sqrt(sum((x - ort) ** 2 for x in nets) / n) if n > 1 else 0.0
    return {"islem": n, "ort": round(ort, 5), "toplam": round(sum(nets), 3),
            "std": round(std, 5), "t": round(ort / (std / math.sqrt(n)), 3) if std > 0 else None}


def derin_asels(veri: dict[str, pd.DataFrame], ctx: dict[str, dict[str, Any]],
                sonuc: dict[str, Any]) -> dict[str, Any]:
    """ASELS 1h akşam (18:00 kapanış -> ertesi açılış) derin inceleme."""
    out: dict[str, Any] = {"saat_tablosu": {}, "asels_7030": {}, "asels_12fold": {},
                           "hold_karsilastirma": {}, "bist_havuz_saat_secimi": {}}
    # 1) Tüm BIST 1h: saat 9..18, burn-in sonrası tam örneklem ortalaması
    for fee_ad, fee in FEES:
        tablo: dict[str, Any] = {}
        for h in range(9, 19):
            cfg = {"ad": f"H{h}", "tur": "H", "hour": h, "hold": 1}
            nets: list[float] = []
            per_sym: dict[str, float] = {}
            for s, c in ctx.items():
                xs = islemler(c, cfg, BURN_IN, c["len"], fee)
                nets.extend(xs)
                if xs:
                    per_sym[s] = round(sum(xs) / len(xs), 4)
            oz = _ozet(nets)
            dd = p69.dsr_hesapla(nets, N_GLOBAL)
            tablo[str(h)] = {**oz, "dsr": dd.get("dsr"), "semboller": per_sym}
        out["saat_tablosu"][fee_ad] = tablo
    # 2) ASELS 18:00 maker: ilk %70 IS / son %30 OOS (burn-in 250)
    for fee_ad, fee in FEES:
        c = ctx["ASELS"]
        cfg = {"ad": "H18", "tur": "H", "hour": 18, "hold": 1}
        xs = islemler(c, cfg, BURN_IN, c["len"], fee)
        # tarih bazlı bölme için işlem bar indekslerini yeniden üret
        n = c["len"]
        is_n = BURN_IN + int((n - BURN_IN) * 0.7)
        tr = islemler(c, cfg, BURN_IN, is_n, fee)
        te = islemler(c, cfg, is_n, n, fee)
        out["asels_7030"][fee_ad] = {
            "is": _ozet(tr), "oos": {**_ozet(te),
                                      "dsr": p69.dsr_hesapla(te, N_GLOBAL).get("dsr")},
            "komsu_17_oos": _ozet(islemler(c, {"ad": "H17", "tur": "H", "hour": 17, "hold": 1},
                                           is_n, n, fee)),
            "komsu_16_oos": _ozet(islemler(c, {"ad": "H16", "tur": "H", "hour": 16, "hold": 1},
                                           is_n, n, fee))}
    # 3) ASELS 12 fold: 10 saat arasından eğitimde seç, OOS'ta ölç
    saat_cfg = [{"ad": f"H{h}", "tur": "H", "hour": h, "hold": 1} for h in range(9, 19)]
    for fee_ad, fee in FEES:
        r = tara({"ASELS": veri["ASELS"]}, {"ASELS": ctx["ASELS"]}, saat_cfg, fee)
        r.pop("_matris", None)
        r.pop("_secilen_islemler", None)
        out["asels_12fold"][fee_ad] = r
    # 4) BIST 1h havuz: 10 saat arasından eğitimde seç, OOS'ta ölç
    for fee_ad, fee in FEES:
        r = tara(veri, ctx, saat_cfg, fee)
        r.pop("_matris", None)
        r.pop("_secilen_islemler", None)
        out["bist_havuz_saat_secimi"][fee_ad] = r
    # 5) Tutma ufku komşuluğu: 18:00 -> sonraki 1 bar (açılış) vs 2 bar
    for fee_ad, fee in FEES:
        for s in ("ASELS", "THYAO", "GARAN", "AKBNK"):
            c = ctx[s]
            for hold in (1, 2):
                xs = islemler(c, {"ad": f"H18_{hold}", "tur": "H", "hour": 18, "hold": hold},
                              BURN_IN, c["len"], fee)
                out["hold_karsilastirma"][f"{s}|{fee_ad}|hold{hold}"] = _ozet(xs)
    # 6) Saat 18:00 sabit kural (seçim yok): 12 fold OOS + yıl bazı (maker/taker)
    folds = walk_forward_folds(min(c["len"] for c in ctx.values()), windows=FOLD,
                               purge_bars=PURGE, embargo_bars=EMBARGO)
    out["saat18_sabit_oos"] = {}
    out["saat18_yil"] = {}
    for fee_ad, fee in FEES:
        cfg18 = {"ad": "H18", "tur": "H", "hour": 18, "hold": 1}
        oos18: list[float] = []
        for _tr_s, _tr_e, te_s, te_e in folds:
            for s, c in ctx.items():
                oos18.extend(islemler(c, cfg18, te_s, te_e, fee))
        out["saat18_sabit_oos"][fee_ad] = {**_ozet(oos18),
                                           "dsr": p69.dsr_hesapla(oos18, N_GLOBAL).get("dsr"),
                                           "dsr_local10": p69.dsr_hesapla(oos18, 10).get("dsr")}
        yil_nets: dict[int, list[float]] = {}
        for s, c in ctx.items():
            close = c["close"]
            yillar = veri[s]["ts"].dt.year.to_numpy()
            sig = c["sig"][("H", 18)]
            for i in range(BURN_IN, c["len"] - 1):
                if sig[i]:
                    yil_nets.setdefault(int(yillar[i]), []).append(
                        (close[i + 1] / close[i] - 1.0) * 100.0 - fee)
        out["saat18_yil"][fee_ad] = {str(y): _ozet(v) for y, v in sorted(yil_nets.items())}
    return out


def derin_bist_4h(veri: dict[str, pd.DataFrame], ctx: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """BIST 4h (günde 3 bar: 09, 13, 17): akşam/kapanış barı 17:00 -> ertesi 09:00."""
    out: dict[str, Any] = {"saat_tablosu": {}, "bar_secimi": {}}
    for fee_ad, fee in FEES:
        tablo: dict[str, Any] = {}
        for h in (9, 13, 17):
            cfg = {"ad": f"H{h}", "tur": "H", "hour": h, "hold": 1}
            nets: list[float] = []
            per_sym: dict[str, float] = {}
            for s, c in ctx.items():
                xs = islemler(c, cfg, BURN_IN, c["len"], fee)
                nets.extend(xs)
                if xs:
                    per_sym[s] = round(sum(xs) / len(xs), 4)
            oz = _ozet(nets)
            oz["dsr"] = p69.dsr_hesapla(nets, N_GLOBAL).get("dsr")
            oz["semboller"] = per_sym
            tablo[str(h)] = oz
        out["saat_tablosu"][fee_ad] = tablo
    cfgler = [{"ad": f"H{h}", "tur": "H", "hour": h, "hold": 1} for h in (9, 13, 17)]
    for fee_ad, fee in FEES:
        r = tara(veri, ctx, cfgler, fee)
        r.pop("_matris", None)
        r.pop("_secilen_islemler", None)
        out["bar_secimi"][fee_ad] = r
    # yıl bazı, sembol bazı, %70/30, tutma komşusu ve maliyet duyarlılığı
    out["yil"] = {}
    out["sembol"] = {}
    out["sembol_oos12"] = {}
    out["asels_7030"] = {}
    out["hold_komsu"] = {}
    out["maliyet_duyarlilik"] = {}
    folds = walk_forward_folds(min(c["len"] for c in ctx.values()), windows=FOLD,
                               purge_bars=PURGE, embargo_bars=EMBARGO)
    for fee_ad, fee in FEES:
        yil_nets: dict[int, list[float]] = {}
        for s, c in ctx.items():
            close = c["close"]
            yillar = veri[s]["ts"].dt.year.to_numpy()
            sig = c["sig"][("H", 17)]
            for i in range(BURN_IN, c["len"] - 1):
                if sig[i]:
                    yil_nets.setdefault(int(yillar[i]), []).append(
                        (close[i + 1] / close[i] - 1.0) * 100.0 - fee)
        out["yil"][fee_ad] = {str(y): _ozet(v) for y, v in sorted(yil_nets.items())}
        sym_oz: dict[str, Any] = {}
        sym_oos: dict[str, Any] = {}
        for s, c in ctx.items():
            xs = islemler(c, {"ad": "H17", "tur": "H", "hour": 17, "hold": 1}, BURN_IN, c["len"], fee)
            sym_oz[s] = _ozet(xs)
            oo: list[float] = []
            for _a, _b, te_s, te_e in folds:
                oo.extend(islemler(c, {"ad": "H17", "tur": "H", "hour": 17, "hold": 1}, te_s, te_e, fee))
            sym_oos[s] = _ozet(oo)
        out["sembol"][fee_ad] = sym_oz
        out["sembol_oos12"][fee_ad] = sym_oos
        # ASELS 70/30 kronolojik (burn-in sonrası ilk %70 IS, son %30 OOS)
        c = ctx["ASELS"]
        n = c["len"]
        is_n = BURN_IN + int((n - BURN_IN) * 0.7)
        out["asels_7030"][fee_ad] = {
            "is": _ozet(islemler(c, {"ad": "H17", "tur": "H", "hour": 17, "hold": 1}, BURN_IN, is_n, fee)),
            "oos": {**_ozet(islemler(c, {"ad": "H17", "tur": "H", "hour": 17, "hold": 1}, is_n, n, fee)),
                    "dsr": p69.dsr_hesapla(islemler(c, {"ad": "H17", "tur": "H", "hour": 17, "hold": 1}, is_n, n, fee), N_GLOBAL).get("dsr")}}
    # parametre komşusu: giriş saati (9/13/17) x tutma (1/2 bar)
    for fee_ad, fee in FEES:
        for h in (9, 13, 17):
            for hold in (1, 2):
                nets: list[float] = []
                for s, c in ctx.items():
                    nets.extend(islemler(c, {"ad": f"H{h}_{hold}", "tur": "H", "hour": h, "hold": hold},
                                          BURN_IN, c["len"], fee))
                out["hold_komsu"][f"{fee_ad}|h{h}|hold{hold}"] = _ozet(nets)
    # maliyet duyarlılığı (tek işlem toplam maliyet puanı): 0.10..0.60
    for cost in (0.10, 0.15, 0.21, 0.40, 0.60):
        nets = []
        for s, c in ctx.items():
            nets.extend(islemler(c, {"ad": "H17", "tur": "H", "hour": 17, "hold": 1},
                                  BURN_IN, c["len"], cost))
        oz = _ozet(nets)
        oz["dsr"] = p69.dsr_hesapla(nets, N_GLOBAL).get("dsr")
        out["maliyet_duyarlilik"][str(cost)] = oz
    return out


def main() -> int:
    veri_kumeleri = [
        ("Binance_TR", "4h", "binance"), ("Binance_TR", "1h", "binance"),
        ("Binance_TR", "1d", "binance"), ("BIST", "4h", "bist"), ("BIST", "1d", "bist"), ("BIST", "1h", "bist"),
    ]
    sonuc: dict[str, Any] = {"fold": FOLD, "purge": PURGE, "embargo": EMBARGO,
                             "n_global": N_GLOBAL, "dsr_min": DSR_MIN, "pbo_max": PBO_MAX,
                             "fees": dict(FEES), "veriler": {}, "tarama": {}}
    for kaynak_ad, aralik, kaynak in veri_kumeleri:
        veri = yukle(kaynak, aralik)
        ctx = _ctx_uret(veri, aralik)
        anahtar = f"{kaynak_ad}_{aralik}"
        sonuc["veriler"][anahtar] = {
            s: {"bar": len(df), "baslangic": str(df["ts"].iloc[0]), "bitis": str(df["ts"].iloc[-1])}
            for s, df in veri.items()}
        cfgler = configlar(aralik, kaynak)
        sonuc["tarama"][anahtar] = {}
        for fee_ad, fee in FEES:
            r = tara(veri, ctx, cfgler, fee)
            matris = r.pop("_matris")
            r.pop("_secilen_islemler")
            sonuc["tarama"][anahtar][fee_ad] = r
            # aile bazında PBO (matris içinden ilgili satırlar)
            aile_pbo: dict[str, Any] = {}
            for aile in sorted({c["aile"] for c in cfgler}):
                m = {k: v for k, v in matris.items() if any(c["ad"] == k and c["aile"] == aile for c in cfgler)}
                aile_pbo[aile] = p69.pbo_hesapla(m).get("pbo")
                for c in cfgler:
                    if c["aile"] == aile:
                        sonuc["tarama"][anahtar][fee_ad]["adaylar"][c["ad"]]["pbo"] = aile_pbo[aile]
            sonuc["tarama"][anahtar][fee_ad]["aile_pbo"] = aile_pbo
        if anahtar == "BIST_4h":
            sonuc["derin_bist_4h"] = derin_bist_4h(veri, ctx)
        if anahtar == "BIST_1h":
            sonuc["derin_asels"] = derin_asels(veri, ctx, sonuc)
    out = json.dumps(sonuc, ensure_ascii=False, default=str, indent=2)
    hedef = ROOT / "results" / "strateji_arastirma_2026_12_17.json"
    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_text(out, encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
