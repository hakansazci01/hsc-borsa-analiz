"""BIST gece taraması — veriyi tazeler, AL/BEKLE/SAT istatistiklerini ölçer.

Gerçek BIST günlük mumları (`users/kline/bist/*_1d_max.csv`, borsapy kaynaklı).
Emir YOK, config DEĞİŞMEZ, gerçek para kapısı AÇILMAZ (NO-GO korunur).
Rapor: `users/bist_research.json`.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

VERI = ROOT / "users" / "kline" / "bist"
RAPOR = ROOT / "users" / "bist_research.json"
UFUK = 10          # ileri getiri ufku (bar)
MALIYET = 0.4      # tur maliyeti %
OOS = 0.30         # son %30 görülmemiş
GECERLI_SAAT = 20  # veri bundan eskiyse tazelenir
MIN_BAR = 600

KOSULLAR: dict[str, Callable[[dict[str, Any]], Any]] = {
    "AL: RSI2<10 (dip)": lambda f: f["rsi2"] < 10,
    "AL: BB alt bant": lambda f: f["c"] < f["bb_alt"],
    "AL: RSI2<10 + rejim": lambda f: (f["rsi2"] < 10) & (f["c"] > f["e200"]),
    "AL: BB alt + rejim": lambda f: (f["c"] < f["bb_alt"]) & (f["c"] > f["e200"]),
    "AL: pullback50 + rejim": lambda f: (f["l"] <= f["e50"]) & (f["c"] > f["e50"]) & (f["c"] > f["e200"]),
    "AL: hacim + pullback20": lambda f: (f["l"] <= f["e20"]) & (f["c"] > f["e20"]) & f["hacim"],
    "BEKLE: rejim ustu": lambda f: f["c"] > f["e200"],
    "BEKLE: rejim alti": lambda f: f["c"] < f["e200"],
    "SAT?: BB ust bant": lambda f: f["c"] > f["bb_ust"],
    "SAT?: RSI2>90": lambda f: f["rsi2"] > 90,
}


def _borsapy_cek(sembol: str) -> pd.DataFrame | None:
    """Gerçek kaynaktan günlük veri; paket yoksa/ağ yoksa None (fail-safe)."""
    import warnings

    import borsapy as bp

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        df = bp.Ticker(sembol).history(period="max", interval="1d")
    if df is None or getattr(df, "empty", True) or len(df) < 300:
        return None
    d = pd.DataFrame(df).reset_index()
    d.columns = [str(x).lower() for x in d.columns]
    if "date" in d.columns:
        d = d.rename(columns={"date": "ts"})
    return d[["ts", "open", "high", "low", "close", "volume"]].dropna()


def tazele(veri_dizini: Path = VERI, fetch: Callable[[str], pd.DataFrame | None] | None = None,
           gecen_saat: int = GECERLI_SAAT, simdi: float | None = None) -> dict[str, int]:
    """Eski dosyaları tazeler; hata olursa ESKİ dosya korunur (uydurma yok)."""
    fetch = fetch or _borsapy_cek
    simdi = time.time() if simdi is None else simdi
    yenilenen = korunan = 0
    for p in sorted(Path(veri_dizini).glob("*_1d_max.csv")):
        if simdi - p.stat().st_mtime < gecen_saat * 3600:
            korunan += 1
            continue
        try:
            df = fetch(p.name.split("_")[0])
            if df is None or len(df) < 300:
                korunan += 1
                continue
            tmp = p.with_suffix(".tmp")
            df.to_csv(tmp, index=False)
            os.replace(tmp, p)
            yenilenen += 1
        except Exception:
            korunan += 1
    return {"yenilenen": yenilenen, "korunan": korunan}


def _ozellikler(df: pd.DataFrame) -> dict[str, Any]:
    c, h, l, v = (df[x].astype(float) for x in ("close", "high", "low", "volume"))
    e20, e50, e200 = (c.ewm(span=n, adjust=False).mean() for n in (20, 50, 200))
    m20, sd20 = c.rolling(20).mean(), c.rolling(20).std()
    d = c.diff()
    kaz = d.clip(lower=0).ewm(alpha=0.5, adjust=False).mean()
    kay = (-d.clip(upper=0)).ewm(alpha=0.5, adjust=False).mean()
    rsi2 = 100 - 100 / (1 + kaz / kay.replace(0, np.nan))
    obv = (np.sign(d) * v).cumsum()
    return {"c": c, "l": l, "e20": e20, "e50": e50, "e200": e200,
            "bb_alt": m20 - 2 * sd20, "bb_ust": m20 + 2 * sd20, "rsi2": rsi2,
            "hacim": obv > obv.ewm(span=20, adjust=False).mean(), "ts": df.ts}


def _ileri(c: np.ndarray, maske: np.ndarray, kes: int, ufuk: int,
           maliyet: float) -> list[float]:
    out: list[float] = []
    i = 0
    while i < len(c):
        if i >= kes and maske[i] and (i == 0 or not maske[i - 1]) and i + ufuk < len(c):
            out.append(float((c[i + ufuk] - c[i]) / c[i] * 100 - maliyet))
            i += ufuk
        else:
            i += 1
    return out


def _tstat(a: list[float]) -> float:
    x = np.asarray(a, dtype=float)
    if len(x) < 3 or x.std(ddof=1) == 0:
        return 0.0
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x))))


def _karar(ort: float | None, t: float) -> str:
    if ort is None:
        return "BEKLE (veri az)"
    if t >= 2 and ort > 0:
        return "AL"
    if t <= -2 and ort < 0:
        return "SAT"
    return "BEKLE"


def olcum(veri_dizini: Path = VERI, oos: float = OOS, ufuk: int = UFUK,
          maliyet: float = MALIYET) -> dict[str, Any]:
    """Salt okuma ölçüm; ağ/emir yok."""
    from ui import edge_senkron as es

    veri: dict[str, pd.DataFrame] = {}
    for p in sorted(Path(veri_dizini).glob("*_1d_max.csv")):
        try:
            df = pd.read_csv(p, parse_dates=["ts"]).sort_values("ts").reset_index(drop=True)
        except Exception:
            continue
        if len(df) >= MIN_BAR and {"close", "high", "low", "volume"}.issubset(df.columns):
            veri[p.name.split("_")[0]] = df
    if len(veri) < 3:
        return {"ok": False, "reason": "bist:veri_yok", "verdict": "NO-GO",
                "live_allowed": False}

    kes_map = {s: int(len(df) * (1 - oos)) for s, df in veri.items()}
    taban: list[float] = []
    for s, df in veri.items():
        c = df.close.astype(float).to_numpy()
        k = kes_map[s]
        taban += [float((c[i + ufuk] - c[i]) / c[i] * 100 - maliyet)
                  for i in range(k, len(c) - ufuk, ufuk)]

    kosullar: dict[str, Any] = {}
    for ad, kos in KOSULLAR.items():
        oos_getiri: list[float] = []
        for s, df in veri.items():
            f = _ozellikler(df)
            maske = kos(f).fillna(False).to_numpy()
            oos_getiri += _ileri(f["c"].to_numpy(), maske, kes_map[s], ufuk, maliyet)
        if len(oos_getiri) < 20:
            kosullar[ad] = {"n": len(oos_getiri), "karar": "BEKLE (veri az)"}
            continue
        ort = float(np.mean(oos_getiri))
        t = _tstat(oos_getiri)
        dsr, _ = es.deflated_sharpe(oos_getiri, len(KOSULLAR))
        kosullar[ad] = {"n": len(oos_getiri), "ort": round(ort, 3),
                        "medyan": round(float(np.median(oos_getiri)), 3),
                        "kazanma_pct": round(float(np.mean(np.asarray(oos_getiri) > 0) * 100), 1),
                        "t": round(t, 2),
                        "dsr": None if dsr is None else round(float(dsr), 4),
                        "karar": _karar(ort, t)}

    taban_ort = float(np.mean(taban)) if taban else None
    al_aday = {ad: v for ad, v in kosullar.items()
               if ad.startswith("AL") and v.get("karar") == "AL"
               and v.get("ort") is not None}
    en_iyi_al = max(al_aday, key=lambda a: al_aday[a]["ort"]) if al_aday else None
    sat = {ad: v for ad, v in kosullar.items() if ad.startswith("SAT?")}
    sat_kaniti = any(v.get("karar") == "SAT" for v in sat.values()) or any(
        (v.get("ort") or 0) < 0 for v in sat.values())
    return {
        "ok": True,
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "evren": len(veri),
        "ufuk_bar": ufuk,
        "maliyet_pct": maliyet,
        "oos_oran": oos,
        "taban_oos_10bar": {
            "n": len(taban), "ort": None if taban_ort is None else round(taban_ort, 3),
            "t": round(_tstat(taban), 2) if taban else None,
        },
        "kosullar": kosullar,
        "en_iyi_al": {"ad": en_iyi_al, **al_aday[en_iyi_al]} if en_iyi_al else None,
        "sat_kaniti": bool(sat_kaniti),
        "not": ("DSR yüksekliği tabanı geçti demek değildir; DSR yalnız Sharpe>0 test eder. "
                "Sinyalle satış kanıtı yoksa çıkış yalnız risk yönetimidir."),
        "verdict": "NO-GO",
        "live_allowed": False,
    }


def calistir(veri_dizini: Path = VERI, rapor: Path = RAPOR,
             fetch: Callable[[str], pd.DataFrame | None] | None = None) -> dict[str, Any]:
    t = tazele(veri_dizini, fetch=fetch)
    o = olcum(veri_dizini)
    o["tazeleme"] = t
    rapor = Path(rapor)
    rapor.parent.mkdir(parents=True, exist_ok=True)
    tmp = rapor.with_suffix(".tmp")
    tmp.write_text(json.dumps(o, ensure_ascii=False, indent=2, default=str),
                   encoding="utf-8")
    os.replace(tmp, rapor)
    return o


def main() -> int:
    try:
        o = calistir()
    except Exception as exc:  # gece taraması asla patlamaz
        print(f"BIST tarama hatası: {type(exc).__name__}: {str(exc)[:160]}")
        return 0
    iyi = o.get("en_iyi_al") or {}
    print(f"BIST: {o.get('evren')} hisse · tazeleme {o.get('tazeleme')} · "
          f"taban %{o.get('taban_oos_10bar', {}).get('ort')} · "
          f"en iyi AL {iyi.get('ad')} ort %{iyi.get('ort')} · "
          f"SAT kanıtı={o.get('sat_kaniti')} · NO-GO")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
