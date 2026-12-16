"""P0-69 — farklı strateji ailesini gerçek veride salt ölçüm (yayın yok).

Veri: P0-26/P0-60 ile aynı gerçek borsapy/BTCTurk mumları (`_uzun_gecmis`),
12.000 bar sınırı aşılarak mümkün olan en uzun geçmiş çekilir.
Walk-forward: 8 fold, purge 30, embargo 3 (`walk_forward_folds`).
Maliyet: `ui.fee_model.from_config` (P0-69 maker düzeltmesiyle) taker tur.

Hipotezler:
  a  Uzun tutma + geniş hedef (1h, 4h): giriş referanstan %x düşüş,
     hedef ≥ 3 × tur maliyeti (≥ 1,8 puan), ATR tabanlı stop,
     en az 24 saat tutma (24 bar @1h, 6 bar @4h).
  b  Trend takibi (1h, 4h): fiyat uzun SMA üstünde ve kısa SMA uzun SMA'yı
     yukarı kesiyor; çıkış ATR izleyen stop, sabit kâr hedefi yok.
  c  En yüksek olasılık dilimi (5m, 15m): `olasilik_portfoy` mantığı ile
     eğitim diliminden öğrenilen olasılık ≥ band (0,60/0,65/0,70) +
     komisyon kapısı (hedef ≥ 3×2×komisyon); hedef/stop/süre çıkışı.

Seçim yapılan her yerde DSR `edge_senkron.deflated_sharpe` ve PBO
`edge_senkron.cscv_pbo` ile raporlanır; eşikler düşürülmez.
Hiçbir dosyaya yazmaz, emir/parametre/ledger'a dokunmaz.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Any

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from borsa_bot.backtest import walk_forward_folds  # noqa: E402
from scripts import ilk_parametre_yayinla as p026  # noqa: E402
from scripts import p0_60_backtest_olcum as p060  # noqa: E402
from ui import edge_senkron  # noqa: E402
from ui import fee_model, ml_filtre  # noqa: E402

SEMBOLLER = ("BTC_TRY", "ETH_TRY")
WINDOWS = 8
PURGE_BARS = 30
EMBARGO_BARS = 3
LIMIT_BY_INTERVAL = {"5m": 30000, "15m": 30000, "1h": 60000, "4h": 60000}
MIN_HEDEF_PUAN = 1.8
KOMISYON_RR = 3.0
HEDEF_MIN_ORANI = 3.0          # hedef ≥ 3 × tur maliyeti

# (a) parametre ızgarası
A_DROP = (0.5, 1.0, 1.5)
A_ATR = (1.2, 1.5, 1.8)
A_HEDEF = (1.8, 2.5, 3.5)
# (b) parametre ızgarası
B_MA = ((20, 100), (50, 200))
B_ATR = (2.0, 3.0)
# (c) parametre ızgarası
C_BAND = (0.60, 0.65, 0.70)
C_HEDEF = (1.8, 2.5)
C_ATR = (1.5, 2.0)
C_HOLD = {"5m": 48, "15m": 24}


def ucret_puani(settings: dict[str, Any] | None = None) -> dict[str, float]:
    cfg = settings if settings is not None else p060._config_risk()
    m = fee_model.from_config(cfg)
    return {
        "taker_puan": round(float(m["round_trip_taker_pct"]) * 100.0, 8),
        "maker_puan": round(float(m["round_trip_maker_pct"]) * 100.0, 8),
        "maker_komisyon_puan": round(float(m["maker_commission_pct"]) * 100.0, 8),
        "taker_komisyon_puan": round(float(m["commission_pct"]) * 100.0, 8),
        "valid": float(m.get("valid", 0.0)),
    }


def giris_hedef_min(hedef_pct: float, cost_pct: float) -> bool:
    """Geniş hedef / komisyon kapısı: hedef ≥ 3 × tur maliyeti ve ≥ 3×2×komisyon."""
    return (float(hedef_pct) >= HEDEF_MIN_ORANI * float(cost_pct)
            and float(hedef_pct) >= KOMISYON_RR * 2.0 * 0.15)


def _kapat(netler: list[float], giris: float, cikis: float,
           cost_pct: float) -> None:
    netler.append(round((cikis / giris - 1.0) * 100.0 - float(cost_pct), 8))


def simule_uzun_tutma(close: np.ndarray, atr: np.ndarray, atr_pct: np.ndarray,
                      entry_drop_pct: float, atr_mult: float, hedef_pct: float,
                      min_hold_bars: int, *, cost_pct: float,
                      giris_kapisi: bool = True, max_loss_pct: float = 0.05,
                      start: int = 0, end: int | None = None) -> list[float]:
    """Hipotez (a): uzun tutma + geniş hedef + ATR stop; net % listesi."""
    n = len(close)
    end = n if end is None else min(int(end), n)
    start = max(0, int(start))
    if not giris_hedef_min(hedef_pct, cost_pct):
        return []
    adim = float(entry_drop_pct) / 100.0
    netler: list[float] = []
    poz: dict[str, float] | None = None
    referans = float(close[start]) if end > start else 0.0
    for i in range(start, end):
        c = float(close[i])
        if poz is None:
            if i > start and c <= referans * (1.0 - adim):
                if giris_kapisi and not p060.giris_izinli(
                        c, float(atr_pct[i]), float(cost_pct), max_loss_pct):
                    continue
                poz = {"giris": c, "peak": c, "bar": float(i),
                       "stop": c - float(atr_mult) * float(atr[i])}
            continue
        poz["peak"] = max(poz["peak"], c)
        if (i - poz["bar"]) < int(min_hold_bars):
            continue
        hedef = poz["giris"] * (1.0 + float(hedef_pct) / 100.0)
        if c >= hedef or c <= poz["stop"]:
            _kapat(netler, poz["giris"], c, float(cost_pct))
            referans = c
            poz = None
    if poz is not None and end > start:
        _kapat(netler, poz["giris"], float(close[end - 1]), float(cost_pct))
    return netler


def trend_sinyalleri(close: np.ndarray, kisa: int, uzun: int) -> np.ndarray:
    """Hipotez (b): fiyat uzun SMA üstünde VE kısa SMA uzun SMA'yı yukarı kesti."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    out = np.zeros(n, dtype=bool)
    if n < uzun + 2:
        return out
    s_kisa = pd.Series(c).rolling(kisa).mean().to_numpy()
    s_uzun = pd.Series(c).rolling(uzun).mean().to_numpy()
    for i in range(uzun, n):
        if (np.isfinite(s_kisa[i]) and np.isfinite(s_uzun[i])
                and np.isfinite(s_kisa[i - 1]) and np.isfinite(s_uzun[i - 1])
                and c[i] > s_uzun[i]
                and s_kisa[i - 1] <= s_uzun[i - 1]
                and s_kisa[i] > s_uzun[i]):
            out[i] = True
    return out


def simule_trend(close: np.ndarray, atr: np.ndarray, sinyal: np.ndarray,
                 atr_mult: float, *, cost_pct: float, start: int = 0,
                 end: int | None = None) -> list[float]:
    """Hipotez (b): trend yönünde giriş, ATR izleyen stop; sabit hedef yok."""
    n = len(close)
    end = n if end is None else min(int(end), n)
    start = max(0, int(start))
    netler: list[float] = []
    poz: dict[str, float] | None = None
    for i in range(start, end):
        c = float(close[i])
        if poz is None:
            if i > start and bool(sinyal[i]):
                poz = {"giris": c, "peak": c, "bar": float(i),
                       "stop": c - float(atr_mult) * float(atr[i])}
            continue
        poz["peak"] = max(poz["peak"], c)
        yeni_stop = poz["peak"] - float(atr_mult) * float(atr[i])
        poz["stop"] = max(poz["stop"], yeni_stop)
        if c <= poz["stop"]:
            _kapat(netler, poz["giris"], c, float(cost_pct))
            poz = None
    if poz is not None and end > start:
        _kapat(netler, poz["giris"], float(close[end - 1]), float(cost_pct))
    return netler


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -20, 20)))


def olasilik_serisi(close: np.ndarray, egitim_bas: int, egitim_son: int,
                    horizon: int = 6) -> np.ndarray:
    """`olasilik_portfoy.probabilities` mantığı; ridge yalnız eğitim dilimine uyar."""
    p = np.asarray(close, dtype=float)
    x = ml_filtre.features(p.tolist())
    y = np.zeros(len(p))
    y[:-horizon] = (p[horizon:] / p[:-horizon] - 1.0) > 0
    xs = x[egitim_bas:egitim_son]
    ys = y[egitim_bas:egitim_son]
    scale = float(np.trace(xs.T @ xs) / max(xs.shape[1], 1))
    alpha = 1e-2 * scale + 1e-9
    beta = ml_filtre._ridge(xs, ys, alpha=alpha)
    return _sigmoid(x @ beta)


def simule_olasilik(close: np.ndarray, atr: np.ndarray, atr_pct: np.ndarray,
                    prob: np.ndarray, band: float, hedef_pct: float,
                    atr_mult: float, max_hold_bars: int, *, cost_pct: float,
                    taraf_komisyon_puani: float = 0.15,
                    giris_kapisi: bool = True, max_loss_pct: float = 0.05,
                    start: int = 0, end: int | None = None) -> list[float]:
    """Hipotez (c): olasılık ≥ band + komisyon kapısı; hedef/stop/süre çıkışı."""
    n = len(close)
    end = n if end is None else min(int(end), n)
    start = max(0, int(start))
    if (float(hedef_pct) < HEDEF_MIN_ORANI * float(cost_pct)
            or float(hedef_pct) < KOMISYON_RR * 2.0 * float(taraf_komisyon_puani)):
        return []
    netler: list[float] = []
    poz: dict[str, float] | None = None
    for i in range(start, end):
        c = float(close[i])
        if poz is None:
            if i > start and float(prob[i]) >= float(band):
                if giris_kapisi and not p060.giris_izinli(
                        c, float(atr_pct[i]), float(cost_pct), max_loss_pct):
                    continue
                poz = {"giris": c, "bar": float(i),
                       "stop": c - float(atr_mult) * float(atr[i])}
            continue
        hedef = poz["giris"] * (1.0 + float(hedef_pct) / 100.0)
        if (c >= hedef or c <= poz["stop"]
                or (i - poz["bar"]) >= int(max_hold_bars)):
            _kapat(netler, poz["giris"], c, float(cost_pct))
            poz = None
    if poz is not None and end > start:
        _kapat(netler, poz["giris"], float(close[end - 1]), float(cost_pct))
    return netler


def ozet_detay(netler: list[float], cost_pct: float) -> dict[str, Any]:
    """P0-60 özeti + kazanma oranı, ort. kazanç/kayıp, ödül-oranı, brüt."""
    o = dict(p060.ozet(netler, cost_pct))
    n = len(netler)
    kaz = [float(v) for v in netler if v > 0]
    kay = [float(v) for v in netler if v <= 0]
    ort_kaz = (sum(kaz) / len(kaz)) if kaz else None
    ort_kay = (abs(sum(kay)) / len(kay)) if kay else None
    ucret_top = n * float(cost_pct)
    o.update({
        "kazanma_orani": round(len(kaz) / n, 6) if n else None,
        "ort_kazanc_puan": round(ort_kaz, 6) if ort_kaz is not None else None,
        "ort_kayip_puan": round(ort_kay, 6) if ort_kay is not None else None,
        "odul_orani": (round(ort_kaz / ort_kay, 6)
                       if ort_kaz is not None and ort_kay and ort_kay > 0
                       else None),
        "brut_toplam_puan": (round(sum(float(v) for v in netler) + ucret_top, 6)
                             if n else None),
        "ucret_toplam_puan": round(ucret_top, 6),
    })
    return o


def dsr_hesapla(pcts: list[float], deneme_sayisi: int) -> dict[str, Any]:
    """`edge_senkron.deflated_sharpe` (satır 151) sarmalı — sonuç/eşik değişmez."""
    deger, neden = edge_senkron.deflated_sharpe(list(pcts), int(deneme_sayisi))
    return {"dsr": deger, "neden": neden, "deneme_sayisi": int(deneme_sayisi),
            "esik": edge_senkron.DSR_MIN}


def pbo_hesapla(matris: dict[str, list[float]]) -> dict[str, Any]:
    """`edge_senkron.cscv_pbo` (satır 205) sarmalı; eşit uzunluğa kırpar."""
    if not matris or any(not v for v in matris.values()):
        return {"pbo": None, "detay": {"konfig_sayisi": len(matris or {})},
                "neden": "PBO: en az bir konfigin OOS işlemi yok",
                "esik": edge_senkron.PBO_MAX}
    ortak = min(len(v) for v in matris.values())
    hizali = {k: [float(x) for x in v[:ortak]] for k, v in matris.items()}
    deger, detay, neden = edge_senkron.cscv_pbo(hizali)
    detay = dict(detay or {})
    detay["kirpma"] = {"ortak_islem": ortak,
                       "konfig_islem": {k: len(v) for k, v in matris.items()}}
    return {"pbo": deger, "detay": detay, "neden": neden,
            "esik": edge_senkron.PBO_MAX}


def veri_yukle(limit_by_interval: dict[str, int], semboller=SEMBOLLER,
               araliklar=("5m", "15m", "1h", "4h"),
               ilerleme: bool = True) -> tuple[dict[tuple[str, str], pd.DataFrame],
                                                list[dict[str, Any]]]:
    veriler: dict[tuple[str, str], pd.DataFrame] = {}
    eksik: list[dict[str, Any]] = []
    for sym in semboller:
        for iv in araliklar:
            hedef = int(limit_by_interval.get(iv, 12000))
            if ilerleme:
                print(f"veri: {sym} {iv} hedef={hedef}", file=sys.stderr, flush=True)
            frame = p026._uzun_gecmis(sym, iv, hedef)
            if frame is None or len(frame) < 200:
                eksik.append({"sembol": sym, "aralik": iv,
                              "neden": "veri yok/yetersiz",
                              "gelen_bar": 0 if frame is None else len(frame)})
                continue
            veriler[(sym, iv)] = frame
    return veriler, eksik


def _foldlari(frame: pd.DataFrame) -> list[tuple[int, int, int, int]]:
    return walk_forward_folds(len(frame), windows=WINDOWS,
                              purge_bars=PURGE_BARS,
                              embargo_bars=EMBARGO_BARS)


def _metrik_ozet(egitim, oos, cost_pct) -> dict[str, Any]:
    return {"egitim": ozet_detay(egitim, cost_pct),
            "oos": ozet_detay(oos, cost_pct)}


def hipotez_a(veriler: dict[tuple[str, str], pd.DataFrame], *,
              cost_pct: float, max_loss_pct: float = 0.05) -> dict[str, Any]:
    kombolar = [(d, a, h) for d in A_DROP for a in A_ATR for h in A_HEDEF]
    egitim_all: list[float] = []
    oos_all: list[float] = []
    per_konfig: dict[str, list[float]] = {}
    secimler: list[dict[str, Any]] = []
    fold_sayilari: dict[str, int] = {}
    for (sym, iv), frame in veriler.items():
        if iv not in ("1h", "4h"):
            continue
        frame = frame.copy()
        frame.index = pd.to_datetime(frame.index)
        close = frame["Close"].astype(float).to_numpy()
        atr = p026._atr(frame)
        atr_pct = np.divide(atr, np.where(close > 0, close, np.nan)) * 100.0
        atr_pct = np.nan_to_num(atr_pct, nan=0.0, posinf=0.0, neginf=0.0)
        min_hold = 24 if iv == "1h" else 6
        folds = _foldlari(frame)
        fold_sayilari[f"{sym}_{iv}"] = len(folds)
        for fi, (tr_s, tr_e, te_s, te_e) in enumerate(folds):
            skor: dict[tuple[float, float, float], float] = {}
            for k in kombolar:
                tr = simule_uzun_tutma(close, atr, atr_pct, k[0], k[1], k[2],
                                       min_hold, cost_pct=cost_pct,
                                       max_loss_pct=max_loss_pct,
                                       start=tr_s, end=tr_e)
                skor[k] = float(np.mean(tr)) if tr else float("-inf")
            sec = max(kombolar, key=lambda k: (skor[k], -k[0], -k[1], -k[2]))
            e = simule_uzun_tutma(close, atr, atr_pct, sec[0], sec[1], sec[2],
                                  min_hold, cost_pct=cost_pct,
                                  max_loss_pct=max_loss_pct,
                                  start=tr_s, end=tr_e)
            o = simule_uzun_tutma(close, atr, atr_pct, sec[0], sec[1], sec[2],
                                  min_hold, cost_pct=cost_pct,
                                  max_loss_pct=max_loss_pct,
                                  start=te_s, end=te_e)
            egitim_all.extend(e)
            oos_all.extend(o)
            for k in kombolar:
                ok = simule_uzun_tutma(close, atr, atr_pct, k[0], k[1], k[2],
                                       min_hold, cost_pct=cost_pct,
                                       max_loss_pct=max_loss_pct,
                                       start=te_s, end=te_e)
                per_konfig.setdefault(f"drop={k[0]},atr={k[1]},hedef={k[2]}",
                                      []).extend(ok)
            secimler.append({"sembol": sym, "aralik": iv, "fold": fi + 1,
                             "secim": f"drop={sec[0]},atr={sec[1]},hedef={sec[2]}",
                             "egitim_islem": len(e), "oos_islem": len(o)})
    sonuc = _metrik_ozet(egitim_all, oos_all, cost_pct)
    sonuc.update({
        "kombinasyon": len(kombolar), "fold_sayilari": fold_sayilari,
        "dsr": dsr_hesapla(oos_all, len(kombolar)),
        "pbo": pbo_hesapla(per_konfig), "secimler": secimler,
    })
    return sonuc


def hipotez_b(veriler: dict[tuple[str, str], pd.DataFrame], *,
              cost_pct: float) -> dict[str, Any]:
    kombolar = [(k, u, a) for (k, u) in B_MA for a in B_ATR]
    egitim_all: list[float] = []
    oos_all: list[float] = []
    per_konfig: dict[str, list[float]] = {}
    secimler: list[dict[str, Any]] = []
    fold_sayilari: dict[str, int] = {}
    for (sym, iv), frame in veriler.items():
        if iv not in ("1h", "4h"):
            continue
        frame = frame.copy()
        frame.index = pd.to_datetime(frame.index)
        close = frame["Close"].astype(float).to_numpy()
        atr = p026._atr(frame)
        folds = _foldlari(frame)
        fold_sayilari[f"{sym}_{iv}"] = len(folds)
        sinyaller = {ma: trend_sinyalleri(close, ma[0], ma[1]) for ma in B_MA}
        for fi, (tr_s, tr_e, te_s, te_e) in enumerate(folds):
            skor: dict[tuple[int, int, float], float] = {}
            for k in kombolar:
                tr = simule_trend(close, atr, sinyaller[(k[0], k[1])], k[2],
                                  cost_pct=cost_pct, start=tr_s, end=tr_e)
                skor[k] = float(np.mean(tr)) if tr else float("-inf")
            sec = max(kombolar, key=lambda k: (skor[k], -k[0], -k[1], -k[2]))
            e = simule_trend(close, atr, sinyaller[(sec[0], sec[1])], sec[2],
                             cost_pct=cost_pct, start=tr_s, end=tr_e)
            o = simule_trend(close, atr, sinyaller[(sec[0], sec[1])], sec[2],
                             cost_pct=cost_pct, start=te_s, end=te_e)
            egitim_all.extend(e)
            oos_all.extend(o)
            for k in kombolar:
                ok = simule_trend(close, atr, sinyaller[(k[0], k[1])], k[2],
                                  cost_pct=cost_pct, start=te_s, end=te_e)
                per_konfig.setdefault(f"kisa={k[0]},uzun={k[1]},atr={k[2]}",
                                      []).extend(ok)
            secimler.append({"sembol": sym, "aralik": iv, "fold": fi + 1,
                             "secim": f"kisa={sec[0]},uzun={sec[1]},atr={sec[2]}",
                             "egitim_islem": len(e), "oos_islem": len(o)})
    sonuc = _metrik_ozet(egitim_all, oos_all, cost_pct)
    sonuc.update({
        "kombinasyon": len(kombolar), "fold_sayilari": fold_sayilari,
        "dsr": dsr_hesapla(oos_all, len(kombolar)),
        "pbo": pbo_hesapla(per_konfig), "secimler": secimler,
    })
    return sonuc


def hipotez_c(veriler: dict[tuple[str, str], pd.DataFrame], *,
              cost_pct: float, max_loss_pct: float = 0.05) -> dict[str, Any]:
    kombolar = [(b, h, a) for b in C_BAND for h in C_HEDEF for a in C_ATR]
    egitim_all: list[float] = []
    oos_all: list[float] = []
    per_konfig: dict[str, list[float]] = {}
    secimler: list[dict[str, Any]] = []
    fold_sayilari: dict[str, int] = {}
    for (sym, iv), frame in veriler.items():
        if iv not in ("5m", "15m"):
            continue
        frame = frame.copy()
        frame.index = pd.to_datetime(frame.index)
        close = frame["Close"].astype(float).to_numpy()
        atr = p026._atr(frame)
        atr_pct = np.divide(atr, np.where(close > 0, close, np.nan)) * 100.0
        atr_pct = np.nan_to_num(atr_pct, nan=0.0, posinf=0.0, neginf=0.0)
        max_hold = C_HOLD.get(iv, 24)
        folds = _foldlari(frame)
        fold_sayilari[f"{sym}_{iv}"] = len(folds)
        for fi, (tr_s, tr_e, te_s, te_e) in enumerate(folds):
            prob = olasilik_serisi(close, tr_s, tr_e)
            skor: dict[tuple[float, float, float], float] = {}
            for k in kombolar:
                tr = simule_olasilik(close, atr, atr_pct, prob, k[0], k[1],
                                     k[2], max_hold, cost_pct=cost_pct,
                                     max_loss_pct=max_loss_pct,
                                     start=tr_s, end=tr_e)
                skor[k] = float(np.mean(tr)) if tr else float("-inf")
            sec = max(kombolar, key=lambda k: (skor[k], -k[0], -k[1], -k[2]))
            e = simule_olasilik(close, atr, atr_pct, prob, sec[0], sec[1],
                                sec[2], max_hold, cost_pct=cost_pct,
                                max_loss_pct=max_loss_pct,
                                start=tr_s, end=tr_e)
            o = simule_olasilik(close, atr, atr_pct, prob, sec[0], sec[1],
                                sec[2], max_hold, cost_pct=cost_pct,
                                max_loss_pct=max_loss_pct,
                                start=te_s, end=te_e)
            egitim_all.extend(e)
            oos_all.extend(o)
            for k in kombolar:
                ok = simule_olasilik(close, atr, atr_pct, prob, k[0], k[1],
                                     k[2], max_hold, cost_pct=cost_pct,
                                     max_loss_pct=max_loss_pct,
                                     start=te_s, end=te_e)
                per_konfig.setdefault(f"band={k[0]},hedef={k[1]},atr={k[2]}",
                                      []).extend(ok)
            secimler.append({"sembol": sym, "aralik": iv, "fold": fi + 1,
                             "secim": f"band={sec[0]},hedef={sec[1]},atr={sec[2]}",
                             "egitim_islem": len(e), "oos_islem": len(o)})
    sonuc = _metrik_ozet(egitim_all, oos_all, cost_pct)
    sonuc.update({
        "kombinasyon": len(kombolar), "fold_sayilari": fold_sayilari,
        "dsr": dsr_hesapla(oos_all, len(kombolar)),
        "pbo": pbo_hesapla(per_konfig), "secimler": secimler,
    })
    return sonuc


def kosum(limit_by_interval: dict[str, int] | None = None, *,
          ilerleme: bool = True,
          veriler: dict[tuple[str, str], pd.DataFrame] | None = None,
          cost_pct: float | None = None,
          max_loss_pct: float | None = None) -> dict[str, Any]:
    risk_cfg = p060._config_risk()
    u = ucret_puani(risk_cfg)
    cost = float(u["taker_puan"]) if cost_pct is None else float(cost_pct)
    ml = (float((risk_cfg.get("risk") or {}).get("stop_loss_pct", 0.05))
          if max_loss_pct is None else float(max_loss_pct))
    limits = limit_by_interval or dict(LIMIT_BY_INTERVAL)
    eksik: list[dict[str, Any]] = []
    if veriler is None:
        veriler, eksik = veri_yukle(limits, ilerleme=ilerleme)
    if not veriler:
        return {"ok": False, "neden": "veri_yok", "eksik": eksik,
                "ucret": u}
    veri_ozet = []
    for (sym, iv), df in veriler.items():
        idx = pd.to_datetime(df.index)
        veri_ozet.append({
            "sembol": sym, "aralik": iv, "bar": len(df),
            "baslangic": str(idx[0]), "bitis": str(idx[-1]),
            "fold": len(_foldlari(df)),
        })
    sonuc: dict[str, Any] = {"ucret": u, "taker_cost_puan": cost,
                             "hedef_min_puan": round(max(
                                 HEDEF_MIN_ORANI * cost,
                                 KOMISYON_RR * 2.0 * 0.15), 8),
                             "windows": WINDOWS, "purge": PURGE_BARS,
                             "embargo": EMBARGO_BARS,
                             "veri": veri_ozet, "eksik_veri": eksik}
    if ilerleme:
        print("  hipotez a ...", file=sys.stderr, flush=True)
    sonuc["a_uzun_tutma"] = hipotez_a(veriler, cost_pct=cost, max_loss_pct=ml)
    if ilerleme:
        print("  hipotez b ...", file=sys.stderr, flush=True)
    sonuc["b_trend"] = hipotez_b(veriler, cost_pct=cost)
    if ilerleme:
        print("  hipotez c ...", file=sys.stderr, flush=True)
    sonuc["c_olasilik"] = hipotez_c(veriler, cost_pct=cost, max_loss_pct=ml)
    return {"ok": True, **sonuc}


def _f(x: Any) -> str:
    if x is None:
        return "veri yok"
    if isinstance(x, float):
        return f"{x:+.4f}"
    return str(x)


def _satir(ad: str, dilim: str, o: dict[str, Any]) -> str:
    return (f"{ad:18s} {dilim:6s} işlem={o['islem']} "
            f"net={_f(o['net_toplam_puan'])} ort={_f(o['ortalama_net'])} "
            f"K/K={o['kazanan']}/{o['kaybeden']} "
            f"kazanma={_f(o['kazanma_orani'])} PF={_f(o['profit_factor'])} "
            f"maxDD={_f(o['maks_dusus_puan'])} "
            f"ortK={_f(o['ort_kazanc_puan'])} ortZ={_f(o['ort_kayip_puan'])} "
            f"ödül={_f(o['odul_orani'])} ücret={_f(o['ucret_toplam_puan'])} "
            f"ücret/kayıp={_f(o['ucretin_toplam_kayba_orani'])}")


def yazdir(sonuc: dict[str, Any]) -> None:
    if not sonuc.get("ok"):
        print("KOŞUM DURDU:", sonuc.get("neden"), "eksik:", sonuc.get("eksik"))
        return
    u = sonuc["ucret"]
    print(f"ÜCRET: taker={u['taker_puan']:.4f} puan maker={u['maker_puan']:.4f} "
          f"puan (maker komisyon={u['maker_komisyon_puan']:.4f} "
          f"taker komisyon={u['taker_komisyon_puan']:.4f} valid={u['valid']})")
    print(f"PARAMETRE: fold={sonuc['windows']} purge={sonuc['purge']} "
          f"embargo={sonuc['embargo']} hedef_min={sonuc['hedef_min_puan']} puan")
    print(f"VERİ: {len(sonuc['veri'])} set, eksik={len(sonuc['eksik_veri'])}")
    for v in sonuc["veri"]:
        print(f"  {v['sembol']} {v['aralik']} {v['bar']} bar "
              f"{v['baslangic']} -> {v['bitis']} fold={v['fold']}")
    for e in sonuc["eksik_veri"]:
        print(f"  EKSİK {e['sembol']} {e['aralik']}: {e['neden']}")
    for ad, anahtar in (("a_uzun_tutma", "a_uzun_tutma"),
                        ("b_trend", "b_trend"),
                        ("c_olasilik", "c_olasilik")):
        blok = sonuc[anahtar]
        print(f"--- {ad} (kombinasyon={blok['kombinasyon']}, "
              f"fold={blok['fold_sayilari']}) ---")
        print(_satir(ad, "eğitim", blok["egitim"]))
        print(_satir(ad, "OOS", blok["oos"]))
        d = blok["dsr"]
        print(f"  DSR={d['dsr']} eşik={d['esik']} N={d['deneme_sayisi']} "
              f"neden={d['neden']}")
        p = blok["pbo"]
        print(f"  PBO={p['pbo']} eşik={p['esik']} detay={p['detay']} "
              f"neden={p['neden']}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="P0-69 strateji ailesi ölçümü (yayın yok)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    sonuc = kosum()
    if args.json:
        print(json.dumps(sonuc, ensure_ascii=False, indent=2))
    else:
        yazdir(sonuc)
    return 0 if sonuc.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
