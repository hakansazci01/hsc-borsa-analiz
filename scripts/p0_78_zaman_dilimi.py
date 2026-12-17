"""5.2 — Zaman dilimi hipotezi (salt ölçüm): veri kaynağındaki mevcut dilimler için ayrı ölçüm.
4+ sembol, 12 fold, purge 30, embargo 3, maker/taker, ortalama tutma. Veri yoksa 'veri yok'."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ARAMA = (ROOT / "users" / "kline", ROOT / "data" / "klines", ROOT / "results" / "klines")
FOLD, PURGE, EMBARGO = 12, 30, 3
DILIMLER = ("gece", "sabah", "ogle", "aksam")
SEMBOLLER = ("BTCTRY", "ETHTRY", "BNBTRY", "SOLTRY", "XRPTRY", "AVAXTRY")
ARALIK = "4h"
TAKER_PUAN, MAKER_PUAN = 0.15, 0.10
DSR_MIN, PBO_MAX = 0.95, 0.10


def veri_bul() -> dict[str, Any]:
    for d in ARAMA:
        if d.exists():
            dosyalar = sorted([p for p in d.glob("*") if p.suffix.lower() in (".csv", ".json")])
            if len(dosyalar) >= 4:
                return {"durum": "veri var", "dosyalar": [str(p) for p in dosyalar]}
    return {"durum": "veri yok", "dosyalar": []}


def dilim(saat: int) -> str:
    return "gece" if saat < 6 else ("sabah" if saat < 12 else ("ogle" if saat < 18 else "aksam"))


def _saat(ts: str) -> int:
    return int(datetime.fromisoformat(str(ts)).hour)


def olc(islemler: list[dict[str, Any]], *, maker: bool = False) -> dict[str, Any]:
    """islemler: {saat, net_pct, tutma_mum} listesi; dilim bazında ayrı özet."""
    out: dict[str, Any] = {}
    for ad in DILIMLER:
        sec = [x for x in islemler if dilim(int(x.get("saat", 0)) % 24) == ad]
        net = [float(x.get("net_pct", 0)) - (0.10 if maker else 0.15) for x in sec]
        tutma = [float(x.get("tutma_mum", 0)) for x in sec]
        out[ad] = {"islem": len(sec),
                   "net_toplam": round(sum(net), 4) if net else None,
                   "ort_tutma": round(sum(tutma) / len(tutma), 2) if tutma else None,
                   "ucret": 0.10 if maker else 0.15}
    return {"dilimler": out, "fold": FOLD, "purge": PURGE, "embargo": EMBARGO,
            "dogrulandi": False, "not": "eşik geçilmeden doğrulandı denmez"}


def gercek_olcum(*, maker: bool = False, yenile: bool = False, aralik: str = ARALIK,
                 kaynak: str = "binance") -> dict[str, Any]:
    """Gerçek kline verisiyle 12 fold OOS zaman dilimi ölçümü (DSR/PBO edge_senkron)."""
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "backend"))
    from borsa_bot.backtest import walk_forward_folds
    from scripts import p0_69_strateji_ailesi as p69
    from scripts import p0_77_hacim_filtresi as h

    semboller = h.BIST_SEMBOLLER if kaynak == "bist" else SEMBOLLER
    etiket = ("borsapy BIST " if kaynak == "bist" else "Binance TR public klines ") + str(aralik)
    veriler: dict[str, list[dict[str, Any]]] = {}
    for s in semboller:
        m = h.veri_getir(s, aralik=aralik, yenile=yenile, kaynak=kaynak)
        if len(m) >= 400:
            veriler[s] = m
    if len(veriler) < 4:
        return {"ok": False, "neden": "veri yok", "sembol_sayisi": len(veriler)}
    ucret = MAKER_PUAN if maker else TAKER_PUAN
    sonuc: dict[str, Any] = {
        "ok": True, "tur": "maker" if maker else "taker", "ucret_puan": ucret,
        "aralik": aralik, "kaynak": etiket,
        "fold": FOLD, "purge": PURGE, "embargo": EMBARGO,
        "dsr_min": DSR_MIN, "pbo_max": PBO_MAX,
        "semboller": {s: {"bar": len(m), "baslangic": m[0]["ts"], "bitis": m[-1]["ts"],
                          "kaynak": etiket} for s, m in veriler.items()},
        "sembol_ozet": {}, "havuz": {}}
    pooled: dict[str, list[dict[str, Any]]] = {d: [] for d in DILIMLER}
    pooled_matris: dict[str, list[float]] = {}
    for s, mumlar in veriler.items():
        folds = walk_forward_folds(len(mumlar), windows=FOLD, purge_bars=PURGE,
                                   embargo_bars=EMBARGO)
        islemler: list[dict[str, Any]] = []
        matris: dict[str, list[float]] = {d: [] for d in DILIMLER}
        for _tr_s, _tr_e, te_s, te_e in folds:
            fold_islem: list[dict[str, Any]] = []
            for i in range(max(int(te_s), 0), min(int(te_e), len(mumlar) - 1)):
                net = (float(mumlar[i + 1]["close"]) / float(mumlar[i]["close"]) - 1) * 100
                tr = {"saat": _saat(mumlar[i]["ts"]), "net_pct": net, "tutma_mum": 1}
                islemler.append(tr)
                fold_islem.append(tr)
            for d in DILIMLER:
                xs = [x["net_pct"] - ucret for x in fold_islem if dilim(x["saat"]) == d]
                matris[d].append(sum(xs) / len(xs) if xs else 0.0)
        ozet = olc(islemler, maker=maker)
        dsr_d = {}
        for d in DILIMLER:
            xs = [x["net_pct"] - ucret for x in islemler if dilim(x["saat"]) == d]
            dd = p69.dsr_hesapla(xs, len(DILIMLER))
            dsr_d[d] = {"dsr": dd.get("dsr"), "deneme": dd.get("deneme_sayisi"),
                        "neden": dd.get("neden")}
        pbo = p69.pbo_hesapla(matris)
        sonuc["sembol_ozet"][s] = {"islem": len(islemler), "dilimler": ozet["dilimler"],
                                   "dsr": dsr_d, "pbo": pbo.get("pbo"),
                                   "pbo_neden": pbo.get("neden")}
        for d in DILIMLER:
            pooled[d].extend(x for x in islemler if dilim(x["saat"]) == d)
            pooled_matris[f"{s}|{d}"] = matris[d]
    pbo_p = p69.pbo_hesapla(pooled_matris)
    for d in DILIMLER:
        xs = [x["net_pct"] - ucret for x in pooled[d]]
        dd = p69.dsr_hesapla(xs, len(DILIMLER))
        oz = olc(pooled[d], maker=maker)["dilimler"][d]
        gecti = (dd.get("dsr") is not None and dd["dsr"] >= DSR_MIN
                 and pbo_p.get("pbo") is not None and pbo_p["pbo"] <= PBO_MAX)
        sonuc["havuz"][d] = {"islem": len(xs), "net_toplam": oz["net_toplam"],
                             "ort_tutma": oz["ort_tutma"], "dsr": dd.get("dsr"),
                             "deneme": dd.get("deneme_sayisi"), "pbo": pbo_p.get("pbo"),
                             "pbo_neden": pbo_p.get("neden"), "dogrulandi": bool(gecti)}
    return sonuc


def rapor() -> str:
    if veri_bul()["durum"] != "veri var":
        return "veri yok"
    r = {"taker": gercek_olcum(maker=False), "maker": gercek_olcum(maker=True)}
    if not r["taker"].get("ok"):
        return "veri yok"
    return json.dumps(r, ensure_ascii=False, default=str)


def _yazdir(r: dict[str, Any]) -> None:
    if not r.get("ok"):
        print("veri yok")
        return
    print(f"Zaman dilimi (5.2) · {r.get('kaynak')} · {r['tur']} ucret={r['ucret_puan']} puan · "
          f"fold={r['fold']} purge={r['purge']} embargo={r['embargo']} · "
          f"eşik DSR>={r['dsr_min']} PBO<={r['pbo_max']}")
    for s, v in r["semboller"].items():
        print(f"  VERI {s}: {v['bar']} bar {v['baslangic']} -> {v['bitis']} ({v['kaynak']})")
    for s, o in r["sembol_ozet"].items():
        dsr_txt = " ".join(f"{d}={o['dsr'][d]['dsr']}" for d in DILIMLER)
        print(f"  {s}: islem={o['islem']} PBO={o['pbo']} | DSR {dsr_txt}")
    print("-- havuz (tüm semboller) --")
    for d in DILIMLER:
        h = r["havuz"][d]
        print(f"  {d}: islem={h['islem']} net_toplam={h['net_toplam']} ort_tutma={h['ort_tutma']} "
              f"DSR={h['dsr']} PBO={h['pbo']} dogrulandi={h['dogrulandi']}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="5.2 zaman dilimi ölçümü (salt rapor)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--yenile", action="store_true", help="gerçek veriyi yeniden çek")
    ap.add_argument("--aralik", default=ARALIK, choices=("4h", "1h", "1d"))
    ap.add_argument("--kaynak", default="binance", choices=("binance", "bist"))
    args = ap.parse_args(argv)
    if veri_bul()["durum"] != "veri var" and not args.yenile:
        print("veri yok")
        return 0
    r = {"taker": gercek_olcum(maker=False, yenile=args.yenile, aralik=args.aralik,
                               kaynak=args.kaynak),
         "maker": gercek_olcum(maker=True, yenile=args.yenile, aralik=args.aralik,
                               kaynak=args.kaynak)}
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2, default=str))
    else:
        _yazdir(r["taker"])
        _yazdir(r["maker"])
    return 0 if r["taker"].get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
