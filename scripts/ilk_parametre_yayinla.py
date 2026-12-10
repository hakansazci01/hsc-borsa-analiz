"""P0-25/P0-26 — PARAMETRE DOĞRULAMA KOŞUMU ve YAYIN.

Veri: gerçek BTCTurk/Binance TR mumları (borsapy; `ui/tr_candles` ile AYNI
kaynak). Uzun geçmiş zaman pencereleriyle SAYFALANARAK çekilir (`_uzun_gecmis`).

Yöntem:
  * Parametre ızgarası: `atr_mult` × `grid_step_pct` (12 kombinasyon).
  * Walk-forward: `borsa_bot.backtest.walk_forward_folds` (purge 30, embargo 3,
    4 çakışmayan train/test penceresi).
  * Her fold'da train diliminde en iyi kombinasyon seçilir, test diliminde
    ölçülür; seçilen kombinasyonun test İŞLEMLERİ OOS sayılır.
  * DSR: `ui.edge_senkron.deflated_sharpe` (deneme sayısı = 12).
  * P0-26 PBO: `ui.edge_senkron.cscv_pbo` artık İŞLEM getirileriyle kurulur
    (`_pbo_islemsel`); konfiglerin işlem sayısı farklı olduğu için ortak
    uzunluğa kırpılır (kirpma miktarı raporda görünür).
  * Kapı: `ui.parametre_kaynagi.kapi` — eşikler DEĞİŞMEZ
    (`ui/order_gate.py:50-56`).
Kapı geçmeyen koşum dosya YAZMAZ. `--all` ile tüm koşumlar tek tabloda
raporlanır; yayın yalnız TEK bir koşum dört kriteri de sağlarsa yapılır.

Kullanım:
    PYTHONPATH="backend;." ./.venv/Scripts/python.exe scripts/ilk_parametre_yayinla.py --all
    ... --interval 1h --symbol BTC_TRY --limit 12000 [--dry]
"""

from __future__ import annotations

import argparse
import pathlib
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from borsa_bot.backtest import walk_forward_folds  # noqa: E402
from ui import edge_senkron, parametre_kaynagi  # noqa: E402

SYMBOL = "BTC_TRY"
INTERVAL = "1h"
LIMIT = 12000
WINDOWS = 4
PURGE_BARS = 30
EMBARGO_BARS = 3
ATR_PERIOD = 14
COST_PCT = 0.20            # tur başına gidiş-dönüş (komisyon + yay + kayma)
ATR_GRID = (1.2, 1.5, 1.8)
STEP_GRID = (0.5, 1.0, 1.5, 2.0)
#: Sayfalama penceresi (gün) — sağlayıcı çok uzun tek isteği kırpıyor.
PENCERE_GUN = {"5m": 14, "15m": 30, "1h": 180, "4h": 365}
MIN_BARS = 200


# ------------------------------------------------------------------ veri
def _uzun_gecmis(symbol: str, interval: str, hedef: int = LIMIT,
                 *, now: datetime | None = None) -> pd.DataFrame | None:
    """Gerçek mumları zamanda geriye doğru parça parça topla (sayfalama)."""
    import borsapy as bp

    try:
        crypto = bp.Crypto(bp.symbol_for(symbol) if hasattr(bp, "symbol_for")
                           else str(symbol).upper().replace("_", ""))
    except Exception:
        return None
    bitis = now or datetime.now(timezone.utc).replace(tzinfo=None)
    parca = timedelta(days=PENCERE_GUN.get(str(interval).lower(), 30))
    parcalar: list[pd.DataFrame] = []
    bos_ust_uste = 0
    while sum(len(p) for p in parcalar) < int(hedef) and bos_ust_uste < 3:
        bas = bitis - parca
        try:
            frame = crypto.history(start=bas.strftime("%Y-%m-%d"),
                                   end=bitis.strftime("%Y-%m-%d"),
                                   interval=interval)
        except Exception:
            frame = None
        if frame is None or len(frame) == 0:
            bos_ust_uste += 1
        else:
            bos_ust_uste = 0
            parcalar.append(frame)
        bitis = bas
        if bitis.year < 2020:
            break
    if not parcalar:
        return None
    birlesik = pd.concat(parcalar)
    birlesik = birlesik[~birlesik.index.duplicated(keep="last")].sort_index()
    return birlesik.tail(int(hedef))


def _atr(frame: pd.DataFrame, period: int = ATR_PERIOD) -> np.ndarray:
    high, low, close = (frame["High"].astype(float), frame["Low"].astype(float),
                        frame["Close"].astype(float))
    tr = pd.concat([high - low, (high - close.shift(1)).abs(),
                    (low - close.shift(1)).abs()], axis=1).max(axis=1)
    return tr.rolling(period, min_periods=period).mean().bfill().to_numpy()


def _simule(close: np.ndarray, atr: np.ndarray, atr_mult: float, step_pct: float,
            start: int, end: int) -> list[float]:
    """Tek pozisyonlu grid + ATR stop → kapanan işlemlerin net % listesi."""
    adim = step_pct / 100.0
    islemler: list[float] = []
    pozisyon: dict[str, float] | None = None
    referans = float(close[start]) if end > start else 0.0
    for i in range(start, end):
        fiyat = float(close[i])
        if pozisyon is None:
            if i > start and fiyat <= referans * (1.0 - adim):
                pozisyon = {"giris": fiyat, "stop": fiyat - atr_mult * float(atr[i]),
                            "hedef": fiyat * (1.0 + adim)}
            continue
        if fiyat >= pozisyon["hedef"] or fiyat <= pozisyon["stop"]:
            islemler.append((fiyat / pozisyon["giris"] - 1.0) * 100.0 - COST_PCT)
            referans = fiyat
            pozisyon = None
    if pozisyon is not None and end > start:      # açık pozisyon son barda kapanır
        islemler.append((float(close[end - 1]) / pozisyon["giris"] - 1.0) * 100.0
                        - COST_PCT)
    return islemler


def _pbo_islemsel(matris: dict[str, list[float]]) -> tuple[float | None,
                                                          dict, str | None]:
    """P0-26 — CSCV artık İŞLEM getirileriyle.

    Konfiglerin işlem sayısı farklıdır; CSCV hizalı seri ister. Bu yüzden her
    konfig en kısa serinin uzunluğuna kırpılır (ilk N işlem) ve kirpma
    raporda açıkça yazılır.
    """
    if not matris or any(not v for v in matris.values()):
        return None, {"konfig_sayisi": len(matris or {})}, (
            "PBO: en az bir konfigin kapalı işlemi yok")
    uzunluklar = {k: len(v) for k, v in matris.items()}
    ortak = min(uzunluklar.values())
    hizali = {k: [float(x) for x in v[:ortak]] for k, v in matris.items()}
    pbo, detay, neden = edge_senkron.cscv_pbo(hizali)
    detay = dict(detay or {})
    detay["kirpma"] = {"ortak_islem": ortak, "konfig_islem": uzunluklar}
    return pbo, detay, neden


def _kombinasyonlar() -> list[tuple[float, float]]:
    return [(a, s) for a in ATR_GRID for s in STEP_GRID]


# ------------------------------------------------------------------ koşum
def kosum(*, limit: int = LIMIT, interval: str = INTERVAL,
          symbol: str = SYMBOL, now: datetime | None = None) -> dict:
    frame = _uzun_gecmis(symbol, interval, limit, now=now)
    if frame is None or len(frame) < MIN_BARS:
        return {"ok": False, "reason_code": "veri_yok",
                "mesaj": f"{symbol} {interval}: mum yok/yetersiz"}
    frame = frame.copy()
    frame.index = pd.to_datetime(frame.index)
    close = frame["Close"].astype(float).to_numpy()
    atr = _atr(frame)
    n = len(close)
    folds = walk_forward_folds(n, windows=WINDOWS, purge_bars=PURGE_BARS,
                              embargo_bars=EMBARGO_BARS)
    if not folds:
        return {"ok": False, "reason_code": "fold_yok",
                "mesaj": f"{n} mum ile çakışmayan walk-forward fold üretilemedi"}

    kombolar = _kombinasyonlar()
    etiket = {k: f"atr={k[0]},grid={k[1]}" for k in kombolar}
    islem_matrisi: dict[str, list[float]] = {etiket[k]: [] for k in kombolar}
    oos_islem: list[float] = []
    secimler: list[tuple[float, float]] = []
    fold_rapor: list[dict] = []

    for (train_s, train_e, test_s, test_e) in folds:
        skor: dict[tuple[float, float], float] = {}
        for kombo in kombolar:
            islemler = _simule(close, atr, kombo[0], kombo[1], train_s, train_e)
            skor[kombo] = float(np.mean(islemler)) if islemler else float("-inf")
        en_iyi = max(kombolar, key=lambda k: (skor[k], -k[0], -k[1]))
        secimler.append(en_iyi)
        for kombo in kombolar:
            islem_matrisi[etiket[kombo]].extend(
                _simule(close, atr, kombo[0], kombo[1], test_s, test_e))
        test_islem = _simule(close, atr, en_iyi[0], en_iyi[1], test_s, test_e)
        oos_islem.extend(test_islem)
        fold_rapor.append({"train": [train_s, train_e], "test": [test_s, test_e],
                           "secim": etiket[en_iyi], "test_islem": len(test_islem),
                           "test_ort_pct": round(float(np.mean(test_islem)), 4)
                           if test_islem else None})

    sayac = Counter(secimler)
    en_cok = max(sayac.values())
    adaylar = [k for k, v in sayac.items() if v == en_cok]
    atr_mult, step_pct = adaylar[-1]

    dsr, dsr_neden = edge_senkron.deflated_sharpe(oos_islem, len(kombolar))
    pbo, pbo_detay, pbo_neden = _pbo_islemsel(islem_matrisi)
    oos, oos_detay, oos_neden = edge_senkron.oos_bolme(oos_islem)
    dogrulama = {
        "islem_sayisi": len(oos_islem),
        "dsr": dsr, "pbo": pbo, "oos_expectancy": oos,
        "egitim_dogrulama_ayri": True,
        "sharpe_oos": edge_senkron._sharpe(oos_islem),
        "deneme_sayisi": len(kombolar),
        "fold_sayisi": len(folds),
        "sembol": symbol, "interval": interval, "mum": n,
        "veri_araligi": [str(frame.index[0]), str(frame.index[-1])],
        "maliyet_pct": COST_PCT,
        "pbo_olcum": "islem_getirisi (kirpilmis)",
    }
    return {"ok": True, "symbol": symbol, "interval": interval, "mum": n,
            "folds": fold_rapor, "secimler": [etiket[k] for k in secimler],
            "atr_mult": atr_mult, "grid_step_pct": step_pct,
            "dogrulama": dogrulama,
            "notlar": {"dsr": dsr_neden, "pbo": pbo_neden, "oos": oos_neden,
                       "pbo_detay": pbo_detay, "oos_bolme": oos_detay}}


# ---------------------------------------------------------------- rapor
def _yazdir(sonuc: dict) -> None:
    print(f"SEMBOL       : {sonuc['symbol']} {sonuc['interval']} "
          f"({sonuc['mum']} mum)")
    print(f"ARALIK       : {sonuc['dogrulama']['veri_araligi']}")
    for f in sonuc["folds"]:
        print(f"  fold train {f['train']} test {f['test']} secim={f['secim']} "
              f"test_islem={f['test_islem']} test_ort%={f['test_ort_pct']}")
    d = sonuc["dogrulama"]
    print(f"ADAY         : atr_mult={sonuc['atr_mult']} "
          f"grid_step_pct={sonuc['grid_step_pct']}")
    print(f"ISLEM (OOS)  : {d['islem_sayisi']}   DSR={d['dsr']}   "
          f"PBO={d['pbo']}   OOS={d['oos_expectancy']}")
    print(f"PBO DETAY    : {sonuc['notlar'].get('pbo_detay')}")
    for ad in ("dsr", "pbo", "oos"):
        neden = sonuc["notlar"].get(ad)
        if isinstance(neden, str):
            print(f"NOT {ad:8s}  : {neden}")


def _satir(sonuc: dict) -> str:
    d = sonuc["dogrulama"]
    return (f"{sonuc['symbol']:8s} {sonuc['interval']:4s} mum={sonuc['mum']:5d} "
            f"islem={d['islem_sayisi']:3d} dsr={_f(d['dsr'])} pbo={_f(d['pbo'])} "
            f"oos={_f(d['oos_expectancy'])} atr={sonuc['atr_mult']} "
            f"grid={sonuc['grid_step_pct']} "
            f"aralik={d['veri_araligi'][0]}→{d['veri_araligi'][1]}")


def _f(x: object) -> str:
    try:
        return f"{float(x):.4f}"
    except (TypeError, ValueError):
        return "None"


def _yayinla(sonuc: dict) -> dict:
    return parametre_kaynagi.yayinla(
        {"atr_mult": sonuc["atr_mult"], "grid_step_pct": sonuc["grid_step_pct"]},
        kosum_id=f"p0_26:{sonuc['symbol']}:{sonuc['interval']}",
        dogrulama=sonuc["dogrulama"], kaynak="p0_26_dogrulama_kosumu")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="P0-25/26 parametre doğrulama + yayın")
    ap.add_argument("--dry", action="store_true", help="yayınlama, yalnız ölç")
    ap.add_argument("--limit", type=int, default=LIMIT)
    ap.add_argument("--interval", default=INTERVAL)
    ap.add_argument("--symbol", default=SYMBOL)
    ap.add_argument("--all", action="store_true",
                    help="5m/15m/1h × BTC_TRY/ETH_TRY tüm koşumlar")
    ns = ap.parse_args(argv)

    if not ns.all:
        sonuc = kosum(limit=ns.limit, interval=ns.interval, symbol=ns.symbol)
        if not sonuc.get("ok"):
            print(f"KOŞUM DURDU: {sonuc['reason_code']} — {sonuc.get('mesaj')}")
            return 2
        _yazdir(sonuc)
        kontrol = parametre_kaynagi.kapi(sonuc["dogrulama"])
        print("KAPI         :", "GEÇTİ" if kontrol["gecti"] else "GEÇMEDİ")
        for k in kontrol["kriterler"]:
            print(f"  - {k['ad']}: deger={k['deger']} esik={k['esik']} "
                  f"gecti={k['gecti']}")
        if not kontrol["gecti"] or ns.dry:
            print("YAYIN        : YAPILMADI")
            return 0 if kontrol["gecti"] else 1
        yayin = _yayinla(sonuc)
        print("YAYIN        :", yayin.get("reason_code"), "sürüm", yayin.get("surum"))
        return _canli_dogrula()

    # --- çoklu koşum: tek tablo, hiçbir koşum "en iyi" diye öne çıkarılmaz.
    gecenler: list[dict] = []
    print(f"{'SEMBOL':8s} {'ARALIK':4s} {'MUM':>9s} {'ISLEM':>5s} {'DSR':>8s} "
          f"{'PBO':>8s} {'OOS':>8s} {'ATR':>4s} {'GRID':>5s}  KAPI")
    for symbol in ("BTC_TRY", "ETH_TRY"):
        for interval in ("5m", "15m", "1h"):
            sonuc = kosum(limit=ns.limit, interval=interval, symbol=symbol)
            if not sonuc.get("ok"):
                print(f"{symbol:8s} {interval:4s} DURDU: {sonuc['reason_code']} "
                      f"— {sonuc.get('mesaj')}")
                continue
            kontrol = parametre_kaynagi.kapi(sonuc["dogrulama"])
            print(_satir(sonuc) + ("  GECTI" if kontrol["gecti"] else "  gecmedi"))
            if kontrol["gecti"]:
                gecenler.append(sonuc)
    print(f"\nKAPIYI GECEN KOSUM: {len(gecenler)}")
    if len(gecenler) != 1 or ns.dry:
        print("YAYIN        : YAPILMADI "
              f"({'tek gecen kosum yok' if not gecenler else 'birden fazla gecen kosum' if len(gecenler) > 1 else '--dry'})")
        return 0 if gecenler and ns.dry else 1
    yayin = _yayinla(gecenler[0])
    print("YAYIN        :", yayin.get("reason_code"), "sürüm", yayin.get("surum"))
    return _canli_dogrula()


def _canli_dogrula() -> int:
    from ui import market_regime

    try:
        print(f"CANLI KARAR  : atr_mult={market_regime.atr_mult()} "
              f"grid_step={market_regime.grid_step()}")
    except parametre_kaynagi.ParametreKaynagiYok as exc:
        print(f"CANLI KARAR  : DURDU ({exc})")
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
