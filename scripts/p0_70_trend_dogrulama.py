"""P0-70 — trend takibi stratejisini BAĞIMSIZ gerçek veri + 8 fold ile doğrula.

Veri: Binance TR halka açık günlük mumları (``api.binance.me``, BTCTRY).
P0-69 farklı kaynak kullandı (borsapy/BTCTurk) — bu kayıt repoda daha önce
kullanılmadı. Veri UYDURULMAZ; çekilemezse "ölçülemedi" yazılır.

Fold: ``borsa_bot.backtest.walk_forward_folds(n, windows=8, purge_bars=30,
embargo_bars=3)``. Her foldda parametreler YALNIZ eğitim diliminde seçilir,
OOS'ta ölçülür.

DSR (``ui/edge_senkron.py:151``):
  DSR = Φ( (SR - SR0)·√(T-1) / √(1 - γ3·SR + (γ4-1)/4·SR²) )
  SR0 = √(1/(T-1))·((1-γ)·z(1-1/N) + γ·z(1-1/(N·e)))
PBO (``ui/edge_senkron.py:205``): CSCV, S blok, tüm yarım-bölmelerde IS'te en iyi
konfig seçilir; OOS sıralaması alt yarımdaysa "overfit" sayılır. PBO = oran.

Eşik: DSR >= 0.95 VE PBO <= 0.10; geçmezse "doğrulanmadı".
Hiçbir dosyaya yazmaz, canlıya parametre yayınlamaz, emir göndermez.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from borsa_bot.backtest import walk_forward_folds  # noqa: E402
from scripts import p0_69_strateji_ailesi as p69  # noqa: E402
from ui import edge_senkron, fee_model  # noqa: E402

WINDOWS = 8
PURGE_BARS = 30
EMBARGO_BARS = 3
TAKER_COST = 0.60          # puan (görev talimatı)
MAKER_COST = 0.40          # puan (görev talimatı)
DSR_MIN = 0.95
PBO_MAX = 0.10
KAYNAK = "Binance TR halka acik klines (api.binance.me, BTCTRY)"
URL = ("https://api.binance.me/api/v3/klines?symbol={sembol}"
       "&interval={interval}&limit={limit}")


def _aralik_beklenen(aralik: str) -> str:
    """Binance aralık kodu (1d/4h/1h) → rapor etiketi."""
    return {"1d": "günlük", "4h": "4 saatlik", "1h": "saatlik"}.get(
        str(aralik), str(aralik))
KOMBOLAR = [(k, u, a) for (k, u) in p69.B_MA for a in p69.B_ATR]


def _json(url: str, timeout: int = 25) -> Any:
    istek = urllib.request.Request(url, headers={"User-Agent": "HSC-Borsa-Analiz/1.0"})
    with urllib.request.urlopen(istek, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def veri_cek(parca: int = 6, limit: int = 1000,
             aralik: str = "4h", sembol: str = "BTCTRY") -> pd.DataFrame:
    """Binance TR'den sayfalayarak gerçek mumlar (en fazla parca×limit)."""
    satirlar: list[list[Any]] = []
    bitis: int | None = None
    # İç sembol ETH_TRY → borsa sembolü ETHTRY (Binance alt çizgi kabul etmez).
    borsa_sembol = str(sembol).replace("_", "").upper()
    for _ in range(int(parca)):
        url = (URL.format(sembol=borsa_sembol, interval=aralik, limit=limit)
               + (f"&endTime={bitis}" if bitis else ""))
        veri = _json(url)
        if not isinstance(veri, list) or not veri:
            break
        satirlar = veri + satirlar
        bitis = int(veri[0][0]) - 1
        if len(veri) < limit:
            break
    if not satirlar:
        raise RuntimeError("veri yok: Binance TR yaniti bos")
    df = pd.DataFrame(satirlar)
    df = df.drop_duplicates(subset=[0]).sort_values(0)
    df[0] = pd.to_datetime(df[0], unit="ms")
    df = df.set_index(0)
    for i, ad in ((1, "Open"), (2, "High"), (3, "Low"), (4, "Close"), (5, "Volume")):
        df[ad] = df[i].astype(float)
    return df[["Open", "High", "Low", "Close", "Volume"]]


def foldlari(n: int, windows: int = WINDOWS) -> list[tuple[int, int, int, int]]:
    return walk_forward_folds(n, windows=int(windows), purge_bars=PURGE_BARS,
                              embargo_bars=EMBARGO_BARS)


def karar(dsr: float | None, pbo: float | None) -> dict[str, Any]:
    """Eşik geçme mantığı: ikisi de bilinmeli ve sınırları sağlamalı."""
    gecti = (dsr is not None and pbo is not None
             and float(dsr) >= DSR_MIN and float(pbo) <= PBO_MAX)
    return {"dogrulandi": bool(gecti),
            "karar": "doğrulandı" if gecti else "doğrulanmadı",
            "dsr": dsr, "pbo": pbo, "dsr_min": DSR_MIN, "pbo_max": PBO_MAX,
            "neden": ("" if gecti else
                      ("DSR bilinmiyor" if dsr is None else
                       "PBO bilinmiyor" if pbo is None else
                       f"DSR {float(dsr):.3f} < {DSR_MIN}" if float(dsr) < DSR_MIN
                       else f"PBO {float(pbo):.3f} > {PBO_MAX}"))}


def maliyetler() -> dict[str, Any]:
    """fee_model'den gerçek oranlar; görev maliyetleri (0.60/0.40) ayrıca yazılır."""
    try:
        m = fee_model.from_config(p69.p060._config_risk())
        model = {"taker_tur_puan": round(float(m["round_trip_taker_pct"]) * 100, 6),
                 "maker_tur_puan": round(float(m["round_trip_maker_pct"]) * 100, 6),
                 "gecerli": float(m.get("valid", 0.0))}
    except Exception as exc:  # noqa: BLE001
        model = {"hata": type(exc).__name__}
    return {"fee_model": model, "kullanilan_taker": TAKER_COST,
            "kullanilan_maker": MAKER_COST}


def kosum(df: pd.DataFrame, *, cost_pct: float,
          windows: int = WINDOWS) -> dict[str, Any]:
    """Walk-forward; her foldda eğitimde seç, OOS'ta ölç."""
    close = df["Close"].astype(float).to_numpy()
    atr = p69.p026._atr(df)
    sinyaller = {ma: p69.trend_sinyalleri(close, ma[0], ma[1])
                 for ma in p69.B_MA}
    folds = foldlari(len(df), windows)
    egitim_all: list[float] = []
    oos_all: list[float] = []
    per_konfig: dict[str, list[float]] = {}
    #: Fold düzeyi matris: her konfig için tam olarak len(folds) değer
    #: (işlem yoksa 0.0). PBO eşit uzunluk ister; bu yüzden ETH gibi az
    #: işlemli veride işlem-düzeyi liste boş kalıp PBO'yu None yapıyordu.
    per_konfig_fold: dict[str, list[float]] = {}
    tablo: list[dict[str, Any]] = []
    secilenler: list[str] = []
    for fi, (tr_s, tr_e, te_s, te_e) in enumerate(folds):
        skor: dict[tuple[int, int, float], float] = {}
        for k in KOMBOLAR:
            tr = p69.simule_trend(close, atr, sinyaller[(k[0], k[1])], k[2],
                                  cost_pct=cost_pct, start=tr_s, end=tr_e)
            skor[k] = float(np.mean(tr)) if tr else float("-inf")
        sec = max(KOMBOLAR, key=lambda k: (skor[k], -k[0], -k[1], -k[2]))
        e = p69.simule_trend(close, atr, sinyaller[(sec[0], sec[1])], sec[2],
                             cost_pct=cost_pct, start=tr_s, end=tr_e)
        o = p69.simule_trend(close, atr, sinyaller[(sec[0], sec[1])], sec[2],
                             cost_pct=cost_pct, start=te_s, end=te_e)
        egitim_all.extend(e)
        oos_all.extend(o)
        for k in KOMBOLAR:
            ok = p69.simule_trend(close, atr, sinyaller[(k[0], k[1])], k[2],
                                  cost_pct=cost_pct, start=te_s, end=te_e)
            ad_k = f"kisa={k[0]},uzun={k[1]},atr={k[2]}"
            per_konfig.setdefault(ad_k, []).extend(ok)
            per_konfig_fold.setdefault(ad_k, []).append(
                float(np.mean(ok)) if ok else 0.0)
        oe = p69.ozet_detay(e, cost_pct)
        oo = p69.ozet_detay(o, cost_pct)
        secilenler.append(f"kisa={sec[0]},uzun={sec[1]},atr={sec[2]}")
        tablo.append({
            "fold": fi + 1,
            "egitim_aralik": [tr_s, tr_e], "oos_aralik": [te_s, te_e],
            "secilen": secilenler[-1],
            "egitim_islem": oe.get("islem", 0),
            "egitim_net_ort": oe.get("ortalama_net"),
            "egitim_pf": oe.get("profit_factor"),
            "oos_islem": oo.get("islem", 0),
            "oos_net_ort": oo.get("ortalama_net"),
            "oos_pf": oo.get("profit_factor"),
        })
    dsr = p69.dsr_hesapla(oos_all, len(KOMBOLAR))
    # PBO fold düzeyinde: her konfig 12 değer taşır → hizalama garantili.
    pbo = p69.pbo_hesapla(per_konfig_fold)
    pbo_islem = p69.pbo_hesapla(per_konfig)
    sonuc = p69._metrik_ozet(egitim_all, oos_all, cost_pct)
    k = karar(dsr.get("dsr"), pbo.get("pbo"))
    return {"cost_pct": cost_pct, "fold_sayisi": len(folds),
            "tablo": tablo, "secilenler": secilenler,
            "secim_sabitligi": (len(set(secilenler)) == 1 if secilenler else None),
            "dsr": dsr, "pbo": pbo, "pbo_islem_duzeyi": pbo_islem,
            "karar": k, "ozet": sonuc, "kombinasyon": len(KOMBOLAR)}


def kosum_hepsi(df: pd.DataFrame, aralik: str = "4h") -> dict[str, Any]:
    idx = pd.to_datetime(df.index)
    return {
        "ok": True,
        "veri": {"kaynak": KAYNAK, "sembol": "BTCTRY", "aralik": aralik,
                 "aralik_etiket": _aralik_beklenen(aralik),
                 "bar": len(df), "baslangic": str(idx[0]),
                 "bitis": str(idx[-1]), "uydurma": False},
        "maliyet": maliyetler(),
        "fold_geometrisi": {"windows": WINDOWS, "purge": PURGE_BARS,
                            "embargo": EMBARGO_BARS},
        "taker": kosum(df, cost_pct=TAKER_COST),
        "maker": kosum(df, cost_pct=MAKER_COST),
    }


def _f(x: Any) -> str:
    if x is None:
        return "veri yok"
    if isinstance(x, float):
        return f"{x:+.4f}"
    return str(x)


def yazdir(sonuc: dict[str, Any]) -> None:
    v = sonuc["veri"]
    print(f"VERI: {v['kaynak']} · {v['sembol']} {v['aralik']} · {v['bar']} bar "
          f"· {v['baslangic']} → {v['bitis']}")
    print(f"MALIYET: {sonuc['maliyet']}")
    for ad in ("taker", "maker"):
        b = sonuc[ad]
        print(f"\n== {ad.upper()} cost={b['cost_pct']:.2f} puan · "
              f"{b['fold_sayisi']} fold · {b['kombinasyon']} kombinasyon ==")
        for r in b["tablo"]:
            print(f"  F{r['fold']}: egitim {r['egitim_aralik']} "
                  f"n={r['egitim_islem']} net={_f(r['egitim_net_ort'])} "
                  f"PF={_f(r['egitim_pf'])} | OOS {r['oos_aralik']} "
                  f"n={r['oos_islem']} net={_f(r['oos_net_ort'])} "
                  f"PF={_f(r['oos_pf'])} · {r['secilen']}")
        d, p, k = b["dsr"], b["pbo"], b["karar"]
        print(f"  DSR={d['dsr']} (eşik {d['esik']}, N={d['deneme_sayisi']}) "
              f"PBO={p['pbo']} (eşik {p['esik']}) → {k['karar']} [{k['neden']}]")
        print(f"  OOS toplam: {b['ozet']['oos']}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="P0-70 trend bağımsız doğrulama")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--aralik", default="4h", choices=("1d", "4h", "1h"))
    ap.add_argument("--parca", type=int, default=6, help="1000 barlik parça sayısı")
    args = ap.parse_args(argv)
    try:
        df = veri_cek(parca=args.parca, aralik=args.aralik)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "neden": f"veri_cekilemedi: "
                          f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 1
    sonuc = kosum_hepsi(df, aralik=args.aralik)
    if args.json:
        print(json.dumps(sonuc, ensure_ascii=False, indent=2, default=str))
    else:
        yazdir(sonuc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

