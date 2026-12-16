"""P0-60 — Düzeltilmiş çıkış kuralı ve P0-58 giriş kapısı ile salt ölçüm.

Yayın YOK; parametre dosyası yazılmaz, config/emir/ledger'a dokunulmaz.
Veri: P0-26 ile aynı gerçek borsapy/BTCTurk mumları (`_uzun_gecmis`).
Sembol/aralık/parametre: BTC_TRY, ETH_TRY × 5m, 15m, 1h; 12 kombinasyon
(atr_mult × grid_step_pct); 4 walk-forward fold (purge 30, embargo 3).

Ölçülen iki iz:
1. `p0_26_motor`: P0-25/P0-26 `_simule` motorunun AYNISI; eski sabit
   COST_PCT=0.20 ve yeni `ui.fee_model` tur maliyeti ile ayrı ayrı.
2. `kural_karsilastirma`: aynı giriş/hedef ile eski hatalı çıkış kuralı
   (HEAD `ui/olasilik_motor.py:255-281` + kârdayken stop `continue`) ve
   düzeltilmiş çıkış kuralı (`ui.olasilik_motor.pozisyon_stopu(cost_pct=...)`,
   kârdayken stop kapanır) — P0-58 giriş kapısı açık/kapalı 4 varyant.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys
from typing import Any

import numpy as np
import pandas as pd
import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from borsa_bot.backtest import walk_forward_folds  # noqa: E402
from scripts import ilk_parametre_yayinla as p026  # noqa: E402
from ui import fee_model  # noqa: E402
from ui import olasilik_motor as om  # noqa: E402

SEMBOLLER = ("BTC_TRY", "ETH_TRY")
ARALIKLAR = ("5m", "15m", "1h")
VARSAYILAN_LIMIT = 12000

ESKI_COST_PCT = 0.20

MODLAR = (
    ("eski", {"cikis_modu": "eski", "giris_kapisi": False}),
    ("cikis_duzeltme", {"cikis_modu": "yeni", "giris_kapisi": False}),
    ("giris_kapisi", {"cikis_modu": "eski", "giris_kapisi": True}),
    ("yeni_tam", {"cikis_modu": "yeni", "giris_kapisi": True}),
)


def _config_risk() -> dict[str, Any]:
    try:
        cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
        if isinstance(cfg, dict) and isinstance(cfg.get("risk"), dict):
            return {"risk": cfg["risk"]}
    except Exception:
        pass
    return {}


def ucret_puani(settings: dict[str, Any] | None = None) -> float:
    """Config risk bloğundan gidiş-dönüş taker maliyetini yüzde puanına çevir."""
    model = fee_model.from_config(settings if settings is not None else _config_risk())
    return round(float(model.get("round_trip_taker_pct", 0.0)) * 100.0, 8)


def eski_stop(entry: float, peak: float, px: float, atr_pct: float) -> float:
    """HEAD `ui/olasilik_motor.py:255-281` eski stop kuralı (maliyet tabanı yok)."""
    if entry <= 0 or not math.isfinite(entry):
        return 0.0
    try:
        atr = max(0.0, float(atr_pct))
    except (TypeError, ValueError):
        atr = 0.0
    r = max(entry * 0.005, atr / 100.0 * entry * 1.5)
    ilk = entry - r
    if px < entry + r:
        return ilk
    if px < entry + 1.5 * r:
        return max(ilk, entry * 1.001)
    if px >= entry + 2.0 * r:
        from ui import kar_odakli_strateji as _kos

        kilit = _kos.kar_kilidi(entry, peak, px, atr)
        if kilit > 0:
            return max(entry * 1.001, kilit)
    return max(entry * 1.001, peak * (1.0 - 2.0 * atr / 100.0))


def giris_izinli(fiyat: float, atr_pct: float, cost_pct: float,
                 max_loss_pct: float = 0.05) -> bool:
    """P0-58 giriş kapısı: ilk stop mesafesi risk.stop_loss_pct'i aşamaz."""
    ilk = om.pozisyon_stopu(float(fiyat), float(fiyat), float(fiyat),
                            float(atr_pct), cost_pct=float(cost_pct) / 100.0)
    karar = om.azami_zarar_kontrolu(float(fiyat), stop_fiyati=ilk,
                                    max_zarar_pct=float(max_loss_pct))
    return bool(karar.get("izin"))


def simule(close: np.ndarray, atr: np.ndarray, atr_pct: np.ndarray,
           atr_mult: float, step_pct: float, *, cost_pct: float,
           cikis_modu: str = "yeni", giris_kapisi: bool = False,
           max_loss_pct: float = 0.05, start: int = 0, end: int | None = None,
           detay: bool = False) -> list[Any]:
    """Grid girişi + hedef/stop çıkışı; net % listesi (fee_model maliyeti düşülür)."""
    n = len(close)
    end = n if end is None else min(int(end), n)
    start = max(0, int(start))
    adim = float(step_pct) / 100.0
    islemler: list[Any] = []
    poz: dict[str, float] | None = None
    referans = float(close[start]) if end > start else 0.0

    def _kapat(cikis: float, neden: str, bar: int) -> None:
        nonlocal referans, poz
        assert poz is not None
        brut = (float(cikis) / poz["giris"] - 1.0) * 100.0
        net = brut - float(cost_pct)
        if detay:
            islemler.append({"giris": poz["giris"], "cikis": float(cikis),
                             "giris_bar": int(poz["bar"]), "cikis_bar": int(bar),
                             "brut_pct": round(brut, 8), "net_pct": round(net, 8),
                             "neden": neden})
        else:
            islemler.append(round(net, 8))
        referans = float(cikis)
        poz = None

    for i in range(start, end):
        fiyat = float(close[i])
        if poz is None:
            if i > start and fiyat <= referans * (1.0 - adim):
                if giris_kapisi and not giris_izinli(
                        fiyat, float(atr_pct[i]), cost_pct, max_loss_pct):
                    continue
                poz = {"giris": fiyat, "peak": fiyat, "bar": float(i)}
            continue
        poz["peak"] = max(poz["peak"], fiyat)
        hedef = poz["giris"] * (1.0 + adim)
        if fiyat >= hedef:
            _kapat(fiyat, "hedef", i)
            continue
        if cikis_modu == "yeni":
            stop = om.pozisyon_stopu(poz["giris"], poz["peak"], fiyat,
                                     float(atr_pct[i]), atr_mult=float(atr_mult),
                                     cost_pct=float(cost_pct) / 100.0)
        else:
            stop = eski_stop(poz["giris"], poz["peak"], fiyat,
                             float(atr_pct[i]))
        if fiyat <= stop:
            # Eski hatalı kural: stop tetiklendi ama fiyat girişin üstünde
            # (kârda) ise satış atlanır; pozisyon tutulmaya devam eder.
            if cikis_modu == "eski" and fiyat > poz["giris"]:
                continue
            _kapat(fiyat, "stop", i)
    if poz is not None and end > start:
        _kapat(float(close[end - 1]), "donem_sonu", end - 1)
    return islemler


def p026_simule(close: np.ndarray, atr: np.ndarray, atr_mult: float,
                step_pct: float, cost_pct: float, start: int, end: int) -> list[float]:
    """P0-25/P0-26 `ilk_parametre_yayinla._simule` aynısı (maliyet dışarıdan)."""
    adim = step_pct / 100.0
    islemler: list[float] = []
    pozisyon: dict[str, float] | None = None
    referans = float(close[start]) if end > start else 0.0
    for i in range(start, end):
        fiyat = float(close[i])
        if pozisyon is None:
            if i > start and fiyat <= referans * (1.0 - adim):
                pozisyon = {"giris": fiyat,
                            "stop": fiyat - atr_mult * float(atr[i]),
                            "hedef": fiyat * (1.0 + adim)}
            continue
        if fiyat >= pozisyon["hedef"] or fiyat <= pozisyon["stop"]:
            islemler.append(round((fiyat / pozisyon["giris"] - 1.0) * 100.0
                                  - float(cost_pct), 8))
            referans = fiyat
            pozisyon = None
    if pozisyon is not None and end > start:
        islemler.append(round((float(close[end - 1]) / pozisyon["giris"] - 1.0)
                              * 100.0 - float(cost_pct), 8))
    return islemler


def ozet(islemler: list[float], cost_pct: float) -> dict[str, Any]:
    """İşlem listesinden net metrikler; eksikte None/veri yok, sıfır uydurma yok."""
    vals = [float(x) for x in islemler]
    n = len(vals)
    if n == 0:
        return {"islem": 0, "net_toplam_puan": None, "ortalama_net": None,
                "kazanan": 0, "kaybeden": 0, "profit_factor": None,
                "en_buyuk_tek_kayip": None, "maks_dusus_puan": None,
                "ucret_toplam_puan": 0.0, "toplam_kayip_puan": None,
                "ucretin_toplam_kayba_orani": None}
    net_top = sum(vals)
    kazanan = [v for v in vals if v > 0]
    kaybeden = [v for v in vals if v <= 0]
    kar_top = sum(kazanan)
    zarar_top = abs(sum(v for v in vals if v < 0))
    en_buyuk_kayip = min(vals)
    kum = 0.0
    tepe = 0.0
    maks_dd = 0.0
    for v in vals:
        kum += v
        tepe = max(tepe, kum)
        maks_dd = max(maks_dd, tepe - kum)
    ucret_top = n * float(cost_pct)
    return {
        "islem": n,
        "net_toplam_puan": round(net_top, 6),
        "ortalama_net": round(net_top / n, 6),
        "kazanan": len(kazanan),
        "kaybeden": len(kaybeden),
        "profit_factor": (round(kar_top / zarar_top, 6)
                          if zarar_top > 0 else None),
        "en_buyuk_tek_kayip": round(en_buyuk_kayip, 6),
        "maks_dusus_puan": round(maks_dd, 6),
        "ucret_toplam_puan": round(ucret_top, 6),
        "toplam_kayip_puan": round(zarar_top, 6),
        "ucretin_toplam_kayba_orani": (round(ucret_top / zarar_top, 6)
                                       if zarar_top > 0 else None),
    }


def _secim(skor: dict[tuple[float, float], float]) -> tuple[float, float]:
    return max(skor, key=lambda k: (skor[k], -k[0], -k[1]))


def walk_forward_olcum(veriler: dict[tuple[str, str], pd.DataFrame], *,
                       cost_pct: float, modlar=MODLAR,
                       max_loss_pct: float = 0.05,
                       ilerleme: bool = False) -> dict[str, Any]:
    """Aynı foldlar üzerinde tüm varyantları salt ölçer."""
    kombolar = p026._kombinasyonlar()
    etiket = {k: f"atr={k[0]},grid={k[1]}" for k in kombolar}
    out: dict[str, Any] = {m: {"egitim": [], "oos": [], "detay": []}
                           for m, _ in modlar}
    for (sym, iv), frame in veriler.items():
        frame = frame.copy()
        frame.index = pd.to_datetime(frame.index)
        close = frame["Close"].astype(float).to_numpy()
        atr = p026._atr(frame)
        atr_pct = np.divide(atr, np.where(close > 0, close, np.nan)) * 100.0
        atr_pct = np.nan_to_num(atr_pct, nan=0.0, posinf=0.0, neginf=0.0)
        n = len(close)
        folds = walk_forward_folds(n, windows=p026.WINDOWS,
                                   purge_bars=p026.PURGE_BARS,
                                   embargo_bars=p026.EMBARGO_BARS)
        for mod, kw in modlar:
            for fi, (train_s, train_e, test_s, test_e) in enumerate(folds):
                skor: dict[tuple[float, float], float] = {}
                for kombo in kombolar:
                    tr = simule(close, atr, atr_pct, kombo[0], kombo[1],
                                cost_pct=cost_pct, start=train_s, end=train_e,
                                max_loss_pct=max_loss_pct, **kw)
                    skor[kombo] = float(np.mean(tr)) if tr else float("-inf")
                sec = _secim(skor)
                egitim = simule(close, atr, atr_pct, sec[0], sec[1],
                                cost_pct=cost_pct, start=train_s, end=train_e,
                                max_loss_pct=max_loss_pct, **kw)
                oos = simule(close, atr, atr_pct, sec[0], sec[1],
                             cost_pct=cost_pct, start=test_s, end=test_e,
                             max_loss_pct=max_loss_pct, **kw)
                out[mod]["egitim"].extend(float(x) for x in egitim)
                out[mod]["oos"].extend(float(x) for x in oos)
                out[mod]["detay"].append({
                    "sembol": sym, "aralik": iv, "fold": fi + 1,
                    "secim": etiket[sec], "egitim_islem": len(egitim),
                    "oos_islem": len(oos),
                    "egitim_net": round(sum(egitim), 6) if egitim else None,
                    "oos_net": round(sum(oos), 6) if oos else None,
                })
            if ilerleme:
                print(f"  {sym} {iv} {mod}: OOS işlem={len(out[mod]['oos'])}",
                      file=sys.stderr, flush=True)
    for mod, _ in modlar:
        out[mod]["egitim_ozet"] = ozet(out[mod]["egitim"], cost_pct)
        out[mod]["oos_ozet"] = ozet(out[mod]["oos"], cost_pct)
    return out


def p026_olcum(veriler: dict[tuple[str, str], pd.DataFrame], *,
               cost_pct: float) -> dict[str, Any]:
    """Literal P0-25/P0-26 motoru: 12 konfig, 4 fold, eğitimde seçim."""
    kombolar = p026._kombinasyonlar()
    etiket = {k: f"atr={k[0]},grid={k[1]}" for k in kombolar}
    egitim_all: list[float] = []
    oos_all: list[float] = []
    detay: list[dict[str, Any]] = []
    for (sym, iv), frame in veriler.items():
        close = frame["Close"].astype(float).to_numpy()
        atr = p026._atr(frame)
        folds = walk_forward_folds(len(close), windows=p026.WINDOWS,
                                   purge_bars=p026.PURGE_BARS,
                                   embargo_bars=p026.EMBARGO_BARS)
        for fi, (train_s, train_e, test_s, test_e) in enumerate(folds):
            skor = {}
            for kombo in kombolar:
                tr = p026_simule(close, atr, kombo[0], kombo[1], cost_pct,
                                 train_s, train_e)
                skor[kombo] = float(np.mean(tr)) if tr else float("-inf")
            sec = _secim(skor)
            egitim = p026_simule(close, atr, sec[0], sec[1], cost_pct,
                                 train_s, train_e)
            oos = p026_simule(close, atr, sec[0], sec[1], cost_pct,
                              test_s, test_e)
            egitim_all.extend(egitim)
            oos_all.extend(oos)
            detay.append({"sembol": sym, "aralik": iv, "fold": fi + 1,
                          "secim": etiket[sec], "egitim_islem": len(egitim),
                          "oos_islem": len(oos),
                          "egitim_net": round(sum(egitim), 6) if egitim else None,
                          "oos_net": round(sum(oos), 6) if oos else None})
    return {"egitim_ozet": ozet(egitim_all, cost_pct),
            "oos_ozet": ozet(oos_all, cost_pct), "detay": detay}


def katki_ayrimi(varyantlar: dict[str, Any]) -> dict[str, Any]:
    """OOS net puan farkını çıkış düzeltmesi / giriş kapısı / etkileşim diye ayır."""
    def _net(mod: str) -> float | None:
        return (varyantlar.get(mod, {}).get("oos_ozet", {})
                .get("net_toplam_puan"))

    eski, cikis, kapi, yeni = (_net("eski"), _net("cikis_duzeltme"),
                               _net("giris_kapisi"), _net("yeni_tam"))
    sonuc: dict[str, Any] = {"eski_oos_net": eski, "cikis_duzeltme_oos_net": cikis,
                             "giris_kapisi_oos_net": kapi, "yeni_tam_oos_net": yeni}
    if None not in (eski, cikis, kapi, yeni):
        sonuc.update({
            "cikis_duzeltmesi_katkisi": round(cikis - eski, 6),
            "giris_kapisi_katkisi_yeni_uzerinden": round(yeni - cikis, 6),
            "giris_kapisi_katkisi_eski_uzerinden": round(kapi - eski, 6),
            "etkilesim": round(yeni - cikis - kapi + eski, 6),
            "toplam_degisim": round(yeni - eski, 6),
        })
    return sonuc


def _veri_yukle(limit: int, semboller=SEMBOLLER, araliklar=ARALIKLAR,
                ilerleme: bool = True) -> tuple[dict[tuple[str, str], pd.DataFrame],
                                                list[dict[str, Any]]]:
    veriler: dict[tuple[str, str], pd.DataFrame] = {}
    eksik: list[dict[str, Any]] = []
    for sym in semboller:
        for iv in araliklar:
            if ilerleme:
                print(f"veri: {sym} {iv} hedef={limit}", file=sys.stderr, flush=True)
            frame = p026._uzun_gecmis(sym, iv, limit)
            if frame is None or len(frame) < p026.MIN_BARS:
                eksik.append({"sembol": sym, "aralik": iv,
                              "neden": "veri yok/yetersiz",
                              "gelen_bar": 0 if frame is None else len(frame)})
                continue
            veriler[(sym, iv)] = frame
    return veriler, eksik


def kosum(limit: int = VARSAYILAN_LIMIT, *, ilerleme: bool = True) -> dict[str, Any]:
    risk_cfg = _config_risk()
    cost = ucret_puani(risk_cfg)
    max_loss = float((risk_cfg.get("risk") or {}).get("stop_loss_pct", 0.05))
    model = fee_model.from_config(risk_cfg)
    veriler, eksik = _veri_yukle(limit, ilerleme=ilerleme)
    veri_ozet = []
    for (sym, iv), df in veriler.items():
        veri_ozet.append({"sembol": sym, "aralik": iv, "bar": len(df),
                          "baslangic": str(pd.to_datetime(df.index[0])),
                          "bitis": str(pd.to_datetime(df.index[-1]))})
    if not veriler:
        return {"ok": False, "neden": "veri_yok", "eksik": eksik,
                "maliyet": {"round_trip_taker_pct": model.get("round_trip_taker_pct"),
                            "cost_puan": cost}}
    varyantlar = walk_forward_olcum(veriler, cost_pct=cost, modlar=MODLAR,
                                    max_loss_pct=max_loss, ilerleme=ilerleme)
    p026_yeni = p026_olcum(veriler, cost_pct=cost)
    p026_eski = p026_olcum(veriler, cost_pct=ESKI_COST_PCT)
    return {
        "ok": True,
        "maliyet": {
            "round_trip_taker_pct": model.get("round_trip_taker_pct"),
            "round_trip_maker_pct": model.get("round_trip_maker_pct"),
            "commission_pct": model.get("commission_pct"),
            "spread_pct": model.get("spread_pct"),
            "slippage_pct": model.get("slippage_pct"),
            "valid": model.get("valid"),
            "cost_puan": cost,
            "p0_26_eski_cost_puan": ESKI_COST_PCT,
        },
        "parametreler": {"atr_grid": list(p026.ATR_GRID),
                         "step_grid": list(p026.STEP_GRID),
                         "kombinasyon": len(p026._kombinasyonlar()),
                         "folds": p026.WINDOWS, "purge": p026.PURGE_BARS,
                         "embargo": p026.EMBARGO_BARS,
                         "max_zarar_esigi": max_loss},
        "veri": veri_ozet, "eksik_veri": eksik,
        "varyantlar": varyantlar,
        "katki": katki_ayrimi(varyantlar),
        "p0_26_motor": {
            "fee_model_cost": p026_yeni,
            "eski_cost_0_20": p026_eski,
        },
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
    m = sonuc["maliyet"]
    print(f"MALİYET: taker tur={m['round_trip_taker_pct']} "
          f"(={m['cost_puan']:.4f} puan) maker={m['round_trip_maker_pct']} "
          f"komisyon={m['commission_pct']} spread={m['spread_pct']} "
          f"kayma={m['slippage_pct']} valid={m['valid']}")
    print(f"PARAMETRE: {sonuc['parametreler']}")
    print(f"VERİ: {len(sonuc['veri'])} set, eksik={len(sonuc['eksik_veri'])}")
    for v in sonuc["veri"]:
        print(f"  {v['sembol']} {v['aralik']} {v['bar']} bar "
              f"{v['baslangic']} -> {v['bitis']}")
    for e in sonuc["eksik_veri"]:
        print(f"  EKSİK {e['sembol']} {e['aralik']}: {e['neden']}")
    for mod in ("eski", "cikis_duzeltme", "giris_kapisi", "yeni_tam"):
        v = sonuc["varyantlar"][mod]
        for taraf in ("egitim_ozet", "oos_ozet"):
            o = v[taraf]
            print(f"{mod:15s} {taraf:12s} işlem={o['islem']} "
                  f"net={_f(o['net_toplam_puan'])} ort={_f(o['ortalama_net'])} "
                  f"K/K={o['kazanan']}/{o['kaybeden']} PF={_f(o['profit_factor'])} "
                  f"en_kotu={_f(o['en_buyuk_tek_kayip'])} "
                  f"maxDD={_f(o['maks_dusus_puan'])} "
                  f"ücret/kayıp={_f(o['ucretin_toplam_kayba_orani'])}")
    print("KATKI:", json.dumps(sonuc["katki"], ensure_ascii=False))
    for ad, blok in sonuc["p0_26_motor"].items():
        for taraf in ("egitim_ozet", "oos_ozet"):
            o = blok[taraf]
            print(f"p0_26[{ad}] {taraf:12s} işlem={o['islem']} "
                  f"net={_f(o['net_toplam_puan'])} ort={_f(o['ortalama_net'])} "
                  f"K/K={o['kazanan']}/{o['kaybeden']} PF={_f(o['profit_factor'])} "
                  f"en_kotu={_f(o['en_buyuk_tek_kayip'])} "
                  f"maxDD={_f(o['maks_dusus_puan'])} "
                  f"ücret/kayıp={_f(o['ucretin_toplam_kayba_orani'])}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="P0-60 salt ölçüm (yayın yok)")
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
