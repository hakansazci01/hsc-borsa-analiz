"""BIST hisse taraması: gerçek OHLCV ile trend/momentum/oynaklık skoru.

Veri kaynağı borsapy'dir; testler sahte fetcher enjekte eder (ağ yok).
Salt okunur analizdir; gerçek emir üretmez: NO-GO.
"""
from __future__ import annotations

from typing import Callable

import pandas as pd

from ui import bar_replay as br

MIN_MUM = 60


def metrikler(df: pd.DataFrame | None) -> dict | None:
    """Tek sembol için tarama metrikleri (yetersiz veri: None)."""
    if df is None or getattr(df, "empty", True) or len(df) < MIN_MUM:
        return None
    kapanis = pd.to_numeric(df["Close"], errors="coerce").dropna()
    if len(kapanis) < MIN_MUM:
        return None
    son = float(kapanis.iloc[-1])
    sma20 = float(kapanis.rolling(20).mean().iloc[-1])
    sma50 = float(kapanis.rolling(50).mean().iloc[-1])
    getiri20 = (son / float(kapanis.iloc[-21]) - 1.0) * 100.0
    gunluk = kapanis.pct_change().tail(20)
    oynaklik = float(gunluk.std()) * (252 ** 0.5) * 100.0
    hacim_oran = None
    if "Volume" in df.columns:
        hacim = pd.to_numeric(df["Volume"], errors="coerce").dropna()
        if len(hacim) >= 30 and float(hacim.tail(30).mean()) > 0:
            hacim_oran = float(hacim.tail(5).mean() / hacim.tail(30).mean())
    return {
        "fiyat": round(son, 4),
        "sma20": round(sma20, 4),
        "sma50": round(sma50, 4),
        "getiri20_pct": round(getiri20, 2),
        "oynaklik_pct": round(oynaklik, 2),
        "rsi14": br.rsi(kapanis, 14),
        "hacim_oran": None if hacim_oran is None else round(hacim_oran, 2),
    }


def skorla(m: dict) -> float:
    """Alınabilirlik skoru: trend + momentum + hacim canlılığı − aşırı oynaklık."""
    skor = 0.0
    if m["fiyat"] > m["sma20"]:
        skor += 25.0
    if m["sma20"] > m["sma50"]:
        skor += 25.0
    skor += max(-20.0, min(20.0, m["getiri20_pct"]))
    rsi = m.get("rsi14")
    if rsi is not None:
        if 40 <= rsi <= 70:
            skor += 15.0
        elif rsi > 80:
            skor -= 10.0  # aşırı kovalama cezası
    ho = m.get("hacim_oran")
    if ho is not None and ho > 1.0:
        skor += min(10.0, (ho - 1.0) * 10.0)
    if m["oynaklik_pct"] > 80.0:
        skor -= 10.0
    return round(skor, 2)


def _borsapy_getir(sembol: str) -> pd.DataFrame:
    import borsapy as bp

    return pd.DataFrame(bp.Ticker(sembol).history(period="6mo", interval="1d"))


def endeks_sembolleri(endeks: str = "XU100",
                      kaynak: list | None = None) -> list[str]:
    """Endeks bileşen sembolleri (borsapy). Hata durumunda boş liste."""
    try:
        if kaynak is None:
            import borsapy as bp

            kaynak = bp.Index(str(endeks).upper()).component_symbols
        return [str(s).strip().upper() for s in (kaynak or [])
                if str(s).strip()]
    except Exception:
        return []


def tara(semboller: list[str],
         veri_getir: Callable[[str], pd.DataFrame] | None = None,
         workers: int = 8, sembol_zaman_asimi: float = 20.0) -> dict:
    """Sembolleri gerçek veriyle (paralel) tarar; skora göre sıralı adaylar döner.

    ``sembol_zaman_asimi``: bir sembol bu sürede yanıt vermezse atlanır
    (ağ kilitlenmesi taramayı durdurmaz; iş parçacığı arka planda biter).
    """
    import math
    import time as _time
    from concurrent.futures import ThreadPoolExecutor, as_completed

    getir = veri_getir or _borsapy_getir
    temiz = [str(s).strip().upper() for s in semboller if str(s).strip()]
    temiz = list(dict.fromkeys(temiz))  # tekilleştir, sırayı koru

    def _bir(sembol: str):
        try:
            m = metrikler(getir(sembol))
            if m is None:
                return sembol, None, "yetersiz_veri"
            return sembol, {"sembol": sembol, "skor": skorla(m), **m}, None
        except Exception as exc:
            return sembol, None, f"{type(exc).__name__}"

    adaylar: list[dict] = []
    hatalar: dict[str, str] = {}
    havuz = ThreadPoolExecutor(max_workers=max(1, int(workers)))
    gelecekler = {havuz.submit(_bir, s): s for s in temiz}
    tur = math.ceil(len(temiz) / max(1, int(workers))) if temiz else 1
    bitis = _time.monotonic() + max(1.0, float(sembol_zaman_asimi)) * tur
    try:
        for gelecek in as_completed(gelecekler,
                                    timeout=max(0.1, bitis - _time.monotonic())):
            sembol, aday, hata = gelecek.result()
            if aday is not None:
                adaylar.append(aday)
            elif hata:
                hatalar[sembol] = hata
    except TimeoutError:
        pass
    for gelecek, sembol in gelecekler.items():
        if not gelecek.done():
            hatalar[sembol] = "zaman_asimi"
            gelecek.cancel()
    havuz.shutdown(wait=False)
    adaylar.sort(key=lambda a: a["skor"], reverse=True)
    return {
        "ok": True,
        "istenen": len(temiz),
        "okunan": len(adaylar),
        "adaylar": adaylar,
        "hatalar": hatalar,
        "live_allowed": False,
    }
