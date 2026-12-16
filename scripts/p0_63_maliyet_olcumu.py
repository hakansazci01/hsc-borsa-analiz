"""P0-63 — maliyet odaklı strateji yenileme ve gerçek veride salt ölçüm.

Yayın YOK: dosya yazmaz, ledger/config/emir/parametre dosyasına dokunmaz.
Veri ve walk-forward düzeni P0-60 ile aynıdır (P0-26 `_uzun_gecmis`,
BTC_TRY+ETH_TRY × 5m/15m/1h, 4 fold, purge 30, embargo 3).
Tüm varyantlar P0-60'ın güncel kuralını (`cikis_modu="yeni"`,
`giris_kapisi=True`) kullanır; fark maliyet, hedef ve dolum varsayımıdır.

Varyantlar:
  a  bugünkü durum: taker her iki yön, ücret fee_model taker (0,60 puan),
     hedefler mevcut ızgara (0,5/1,0/1,5/2,0)
  b  iki taraf maker, aynı hedefler (fee_model maker + duyarlılık 0,20)
  c  hedef ≥ 1,8 puan (tek hedef: 1,8/2,0/2,5/3,0), taker
  d  c + iki taraf maker
  e  d + sıkı komisyon kapısı (beklenen ≥ 8×2×komisyon = 2,4 puan)

Maker dolum senaryoları:
  * maker_100       : %100 dolum varsayımı — limit fiyatına her zaman dolar
                      (giriş limit fiyatından, hedef limit fiyatından kapanır).
  * maker_gercekci  : emir ancak fiyat sonraki mumlarda limiti geçerse dolar;
                      giriş için Low ≤ limit, hedef için High ≥ hedef şartı.
                      Dolmayan emir = işlem yok. Stop / dönem sonu çıkışı
                      piyasa emri sayılır ve taker ücreti yazılır.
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
from ui import fee_model  # noqa: E402
from ui import olasilik_motor as om  # noqa: E402

HEDEFLER_MEVCUT = (0.5, 1.0, 1.5, 2.0)
HEDEFLER_GE_1_8 = (1.8, 2.0, 2.5, 3.0)
HEDEF_TABANI = 1.8
MAKER_020_PUAN = 0.20          # ui/economics.py:18 eski sabit (duyarlılık)
RR_K_SIKI = 8.0                # commission_gate sıkılaştırılmış çarpanı
VARSAYILAN_LIMIT = 12000


def ucret_bilgisi(settings: dict[str, Any] | None = None) -> dict[str, float]:
    """fee_model'den tur maliyetleri (puan) + commission_gate için taraf komisyonu."""
    cfg = settings if settings is not None else p060._config_risk()
    model = fee_model.from_config(cfg)
    return {
        "taker_puan": round(float(model["round_trip_taker_pct"]) * 100.0, 8),
        "maker_puan": round(float(model["round_trip_maker_pct"]) * 100.0, 8),
        "komisyon_puani": round(float(model["commission_pct"]) * 100.0, 8),
        "valid": float(model.get("valid", 0.0)),
    }


def kombinasyonlar(hedefler: tuple[float, ...], rr_k: float = 0.0,
                   taraf_komisyon_puani: float = 0.30) -> list[tuple[float, float]]:
    """(atr_mult, hedef_pct) çiftleri; sıkı komisyon kapısı altındaki hedefler elenir."""
    esik = rr_k * 2.0 * float(taraf_komisyon_puani) if rr_k > 0 else 0.0
    return [(a, h) for a in p026.ATR_GRID for h in hedefler if h >= esik]


def simule(close: np.ndarray, high: np.ndarray, low: np.ndarray,
           atr: np.ndarray, atr_pct: np.ndarray, atr_mult: float,
           hedef_pct: float, *, cost_pct: float, fill: str = "taker",
           taker_cost_pct: float | None = None,
           cikis_modu: str = "yeni", giris_kapisi: bool = True,
           max_loss_pct: float = 0.05, taraf_komisyon_puani: float = 0.30,
           rr_k: float = 0.0, min_hedef_pct: float = 0.0,
           start: int = 0, end: int | None = None) -> tuple[list[float],
                                                            list[float]]:
    """Tek pozisyonlu grid + hedef/stop; (net % listesi, ücret % listesi)."""
    n = len(close)
    end = n if end is None else min(int(end), n)
    start = max(0, int(start))
    h_hedef = float(hedef_pct)
    if h_hedef <= 0 or h_hedef < float(min_hedef_pct):
        return [], []
    if rr_k > 0 and h_hedef < rr_k * 2.0 * float(taraf_komisyon_puani):
        return [], []
    taker_u = float(cost_pct if taker_cost_pct is None else taker_cost_pct)
    adim = h_hedef / 100.0
    netler: list[float] = []
    ucretler: list[float] = []
    poz: dict[str, float] | None = None
    referans = float(close[start]) if end > start else 0.0

    def _kapat(cikis: float, neden: str) -> None:
        nonlocal referans, poz
        assert poz is not None
        brut = (float(cikis) / poz["giris"] - 1.0) * 100.0
        if fill == "taker" or neden == "hedef":
            ucret = float(cost_pct)
        else:
            ucret = taker_u
        netler.append(round(brut - ucret, 8))
        ucretler.append(round(ucret, 8))
        referans = float(cikis)
        poz = None

    for i in range(start, end):
        c = float(close[i])
        h = float(high[i])
        lw = float(low[i])
        if poz is None:
            if i <= start:
                continue
            limit = referans * (1.0 - adim)
            tetik = False
            giris = 0.0
            if fill == "taker":
                if c <= limit:
                    tetik, giris = True, c
            elif fill == "maker_100":
                if c <= limit:
                    tetik, giris = True, limit
            elif fill == "maker_gercekci":
                if lw <= limit:
                    tetik, giris = True, limit
            else:
                raise ValueError(f"bilinmeyen dolum modu: {fill}")
            if not tetik:
                continue
            if giris_kapisi and not p060.giris_izinli(
                    giris, float(atr_pct[i]), float(cost_pct), max_loss_pct):
                continue
            poz = {"giris": giris, "peak": giris, "bar": float(i)}
            continue
        poz["peak"] = max(poz["peak"], c)
        hedef = poz["giris"] * (1.0 + adim)
        if fill == "taker":
            if c >= hedef:
                _kapat(c, "hedef")
                continue
        elif fill == "maker_100":
            if c >= hedef:
                _kapat(hedef, "hedef")
                continue
        else:
            if h >= hedef:
                _kapat(hedef, "hedef")
                continue
        if cikis_modu == "yeni":
            stop = om.pozisyon_stopu(poz["giris"], poz["peak"], c,
                                     float(atr_pct[i]), atr_mult=float(atr_mult),
                                     cost_pct=float(cost_pct) / 100.0)
        else:
            stop = p060.eski_stop(poz["giris"], poz["peak"], c,
                                  float(atr_pct[i]))
        if c <= stop:
            if cikis_modu == "eski" and c > poz["giris"]:
                continue
            _kapat(c, "stop")
    if poz is not None and end > start:
        _kapat(float(close[end - 1]), "donem_sonu")
    return netler, ucretler


def ozet_uyumlu(netler: list[float], ucretler: list[float]) -> dict[str, Any]:
    """p060.ozet ile aynı metrikler; ücret toplamı gerçek ücretlerden gelir."""
    n = len(netler)
    if n == 0:
        return p060.ozet([], 0.0)
    return p060.ozet(netler, sum(ucretler) / n)


def varyantlar(u: dict[str, float]) -> tuple[list[dict[str, Any]], float]:
    taker = float(u["taker_puan"])
    maker = float(u["maker_puan"])
    kom = float(u["komisyon_puani"])
    return [
        {"ad": "a_referans_taker", "hedefler": HEDEFLER_MEVCUT,
         "fill": "taker", "ucret": taker, "taker_ucret": taker, "rr_k": 0.0},
        {"ad": "b_maker_fee_model_100", "hedefler": HEDEFLER_MEVCUT,
         "fill": "maker_100", "ucret": maker, "taker_ucret": taker, "rr_k": 0.0},
        {"ad": "b_maker_fee_model_gercekci", "hedefler": HEDEFLER_MEVCUT,
         "fill": "maker_gercekci", "ucret": maker, "taker_ucret": taker, "rr_k": 0.0},
        {"ad": "b_maker_0_20_100", "hedefler": HEDEFLER_MEVCUT,
         "fill": "maker_100", "ucret": MAKER_020_PUAN, "taker_ucret": taker, "rr_k": 0.0},
        {"ad": "c_hedef_ge_1_8_taker", "hedefler": HEDEFLER_GE_1_8,
         "fill": "taker", "ucret": taker, "taker_ucret": taker, "rr_k": 0.0},
        {"ad": "d_hedef_maker_fee_model_100", "hedefler": HEDEFLER_GE_1_8,
         "fill": "maker_100", "ucret": maker, "taker_ucret": taker, "rr_k": 0.0},
        {"ad": "d_hedef_maker_fee_model_gercekci", "hedefler": HEDEFLER_GE_1_8,
         "fill": "maker_gercekci", "ucret": maker, "taker_ucret": taker, "rr_k": 0.0},
        {"ad": "d_hedef_maker_0_20_100", "hedefler": HEDEFLER_GE_1_8,
         "fill": "maker_100", "ucret": MAKER_020_PUAN, "taker_ucret": taker, "rr_k": 0.0},
        {"ad": "e_sik_kapi_fee_model_100", "hedefler": HEDEFLER_GE_1_8,
         "fill": "maker_100", "ucret": maker, "taker_ucret": taker, "rr_k": RR_K_SIKI},
        {"ad": "e_sik_kapi_fee_model_gercekci", "hedefler": HEDEFLER_GE_1_8,
         "fill": "maker_gercekci", "ucret": maker, "taker_ucret": taker, "rr_k": RR_K_SIKI},
    ], kom


def walk_forward(veriler: dict[tuple[str, str], pd.DataFrame], *,
                 v: dict[str, Any], komisyon_puani: float,
                 max_loss_pct: float = 0.05) -> dict[str, Any]:
    """Tek varyantı aynı 4 fold üzerinde ölçer; eğitim ve OOS ayrı."""
    netler = {"egitim": [], "oos": []}
    ucretler = {"egitim": [], "oos": []}
    kom_tr = [(a, h) for a, h in kombinasyonlar(v["hedefler"], v["rr_k"],
                                                 komisyon_puani)]
    etiket = {k: f"atr={k[0]},hedef={k[1]}" for k in kom_tr}
    detay: list[dict[str, Any]] = []
    for (sym, iv), frame in veriler.items():
        frame = frame.copy()
        frame.index = pd.to_datetime(frame.index)
        close = frame["Close"].astype(float).to_numpy()
        high = frame["High"].astype(float).to_numpy()
        low = frame["Low"].astype(float).to_numpy()
        atr = p026._atr(frame)
        atr_pct = np.divide(atr, np.where(close > 0, close, np.nan)) * 100.0
        atr_pct = np.nan_to_num(atr_pct, nan=0.0, posinf=0.0, neginf=0.0)
        folds = walk_forward_folds(
            len(close), windows=p026.WINDOWS, purge_bars=p026.PURGE_BARS,
            embargo_bars=p026.EMBARGO_BARS)
        ortak = dict(cost_pct=float(v["ucret"]),
                     taker_cost_pct=float(v["taker_ucret"]),
                     fill=v["fill"], taraf_komisyon_puani=komisyon_puani,
                     rr_k=float(v["rr_k"]), max_loss_pct=max_loss_pct)
        for fi, (train_s, train_e, test_s, test_e) in enumerate(folds):
            skor: dict[tuple[float, float], float] = {}
            for kombo in kom_tr:
                tr, _ = simule(close, high, low, atr, atr_pct, kombo[0],
                               kombo[1], start=train_s, end=train_e, **ortak)
                skor[kombo] = float(np.mean(tr)) if tr else float("-inf")
            sec = p060._secim(skor)
            e_net, e_uc = simule(close, high, low, atr, atr_pct, sec[0],
                                 sec[1], start=train_s, end=train_e, **ortak)
            o_net, o_uc = simule(close, high, low, atr, atr_pct, sec[0],
                                 sec[1], start=test_s, end=test_e, **ortak)
            netler["egitim"].extend(e_net)
            netler["oos"].extend(o_net)
            ucretler["egitim"].extend(e_uc)
            ucretler["oos"].extend(o_uc)
            detay.append({
                "sembol": sym, "aralik": iv, "fold": fi + 1,
                "secim": etiket.get(sec, str(sec)),
                "egitim_islem": len(e_net), "oos_islem": len(o_net),
                "egitim_net": round(sum(e_net), 6) if e_net else None,
                "oos_net": round(sum(o_net), 6) if o_net else None,
            })
    return {
        "egitim_ozet": ozet_uyumlu(netler["egitim"], ucretler["egitim"]),
        "oos_ozet": ozet_uyumlu(netler["oos"], ucretler["oos"]),
        "detay": detay,
    }


def kosum(limit: int = VARSAYILAN_LIMIT, *, ilerleme: bool = True,
          veriler: dict[tuple[str, str], pd.DataFrame] | None = None,
          ucret: dict[str, float] | None = None,
          max_loss_pct: float | None = None) -> dict[str, Any]:
    risk_cfg = p060._config_risk()
    u = ucret if ucret is not None else ucret_bilgisi(risk_cfg)
    ml = (float((risk_cfg.get("risk") or {}).get("stop_loss_pct", 0.05))
          if max_loss_pct is None else float(max_loss_pct))
    eksik: list[dict[str, Any]] = []
    if veriler is None:
        veriler, eksik = p060._veri_yukle(limit, ilerleme=ilerleme)
    if not veriler:
        return {"ok": False, "neden": "veri_yok", "eksik": eksik,
                "ucret": u}
    veri_ozet = [
        {"sembol": sym, "aralik": iv, "bar": len(df),
         "baslangic": str(pd.to_datetime(df.index[0])),
         "bitis": str(pd.to_datetime(df.index[-1]))}
        for (sym, iv), df in veriler.items()
    ]
    vs, kom = varyantlar(u)
    sonuc: dict[str, Any] = {}
    for v in vs:
        if ilerleme:
            print(f"  {v['ad']} ...", file=sys.stderr, flush=True)
        sonuc[v["ad"]] = walk_forward(
            veriler, v=v, komisyon_puani=kom, max_loss_pct=ml)
    return {
        "ok": True,
        "ucret": u,
        "hedef_tabani": HEDEF_TABANI,
        "rr_k_siki": RR_K_SIKI,
        "komisyon_kapisi_esigi_puan": round(RR_K_SIKI * 2.0 * kom, 8),
        "max_zarar_esigi": ml,
        "veri": veri_ozet,
        "eksik_veri": eksik,
        "varyantlar": sonuc,
    }


def _f(x: Any) -> str:
    if x is None:
        return "veri yok"
    if isinstance(x, float):
        return f"{x:+.4f}"
    return str(x)


def yazdir(sonuc: dict[str, Any]) -> None:
    if not sonuc.get("ok"):
        print("KOŞUM DURDU:", sonuc.get("neden"), "eksik:", sonuc.get("eksik"))
        return
    u = sonuc["ucret"]
    print(f"ÜCRET: taker={u['taker_puan']:.4f} puan maker={u['maker_puan']:.4f} "
          f"puan komisyon={u['komisyon_puani']:.4f} puan valid={u['valid']}")
    print(f"HEDEF TABANI={sonuc['hedef_tabani']} "
          f"SIKI KAPI (rr_k={sonuc['rr_k_siki']}) "
          f"hedef eşiği={sonuc['komisyon_kapisi_esigi_puan']} puan")
    print(f"VERİ: {len(sonuc['veri'])} set, eksik={len(sonuc['eksik_veri'])}")
    for v in sonuc["veri"]:
        print(f"  {v['sembol']} {v['aralik']} {v['bar']} bar "
              f"{v['baslangic']} -> {v['bitis']}")
    for e in sonuc["eksik_veri"]:
        print(f"  EKSİK {e['sembol']} {e['aralik']}: {e['neden']}")
    for ad, blok in sonuc["varyantlar"].items():
        for taraf in ("egitim_ozet", "oos_ozet"):
            o = blok[taraf]
            print(f"{ad:32s} {taraf:12s} işlem={o['islem']} "
                  f"net={_f(o['net_toplam_puan'])} ort={_f(o['ortalama_net'])} "
                  f"K/K={o['kazanan']}/{o['kaybeden']} PF={_f(o['profit_factor'])} "
                  f"maxDD={_f(o['maks_dusus_puan'])} "
                  f"ücret/kayıp={_f(o['ucretin_toplam_kayba_orani'])}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="P0-63 maliyet ölçümü (yayın yok)")
    ap.add_argument("--limit", type=int, default=VARSAYILAN_LIMIT)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    sonuc = kosum(limit=args.limit)
    if args.json:
        print(json.dumps(sonuc, ensure_ascii=False, indent=2))
    else:
        yazdir(sonuc)
    return 0 if sonuc.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
