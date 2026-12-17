"""5.1 — Hacim filtresi hipotezi (salt ölçüm). Gerçek veri yoksa 'veri yok' döner.
Eşik/pencereler yalnız eğitimde seçilir, OOS'ta sabit tutulur; DSR>=0.95 ve PBO<=0.10
geçilmeden 'doğrulandı' denmez. Yayın/emir yok."""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ARAMA = (ROOT / "users" / "kline", ROOT / "data" / "klines", ROOT / "results" / "klines")
FOLD, PURGE, EMBARGO = 12, 30, 3
SEMBOLLER = ("BTCTRY", "ETHTRY", "BNBTRY", "SOLTRY", "XRPTRY", "AVAXTRY")
BIST_SEMBOLLER = ("THYAO", "GARAN", "AKBNK", "ASELS", "SISE",
                  "EREGL", "TUPRS", "KCHOL", "SAHOL", "BIMAS")
ARALIK, PARCA = "4h", 10
N_DEGERLERI = (5, 10, 20)
Q_DEGERLERI = (0.0, 0.25, 0.5, 0.75)
TAKER_PUAN, MAKER_PUAN = 0.15, 0.10
DSR_MIN, PBO_MAX = 0.95, 0.10


def veri_bul() -> dict[str, Any]:
    for d in ARAMA:
        if d.exists():
            dosyalar = sorted([p for p in d.glob("*") if p.suffix.lower() in (".csv", ".json")])
            if len(dosyalar) >= 4:
                return {"durum": "veri var", "dosyalar": [str(p) for p in dosyalar]}
    return {"durum": "veri yok", "dosyalar": []}


def veri_oku(yol: str | Path) -> list[dict[str, Any]]:
    """Gerçek kline CSV: ts,open,high,low,close,volume → mum listesi."""
    out: list[dict[str, Any]] = []
    with open(yol, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            out.append({"ts": row["ts"], "open": float(row["open"]),
                        "high": float(row["high"]), "low": float(row["low"]),
                        "close": float(row["close"]), "volume": float(row["volume"])})
    return out


def veri_getir(sembol: str, aralik: str = ARALIK, parca: int = PARCA,
               yenile: bool = False, kaynak: str = "binance") -> list[dict[str, Any]]:
    """Yerel gerçek CSV varsa oku; yoksa Binance TR public klines'tan çek ve yaz.
    kaynak="bist" ise yerel borsapy BIST CSV'si okunur (users/kline/bist)."""
    if kaynak == "bist":
        p = ARAMA[0] / "bist" / f"{sembol}_{aralik}.csv"
        if not p.exists():
            raise FileNotFoundError(f"BIST verisi yok: {p}")
        return veri_oku(p)
    for d in ARAMA:
        p = d / f"{sembol}_{aralik}.csv"
        if p.exists() and not yenile:
            return veri_oku(p)
    sys.path.insert(0, str(ROOT))
    from scripts import p0_70_trend_dogrulama as p70
    df = p70.veri_cek(parca=parca, aralik=aralik, sembol=sembol)
    d = ARAMA[0]
    d.mkdir(parents=True, exist_ok=True)
    df.index.name = "ts"
    p = d / f"{sembol}_{aralik}.csv"
    df.to_csv(p, header=["open", "high", "low", "close", "volume"])
    return veri_oku(p)


def _pf(islemler: list[float]) -> float:
    kar = sum(x for x in islemler if x > 0)
    zar = -sum(x for x in islemler if x < 0)
    return kar / zar if zar > 0 else (float("inf") if kar > 0 else 0.0)


def olc(mumlar: list[dict[str, float]], *, n: int, esik: float, maker: bool = False) -> dict[str, Any]:
    """mumlar: {close, volume}; filtre: son N mum ort. hacim < esik ise giriş yok."""
    islemler: list[float] = []
    for i in range(n, len(mumlar) - 1):
        ort = sum(float(m["volume"]) for m in mumlar[i - n:i]) / n
        if ort >= esik:
            getiri = (float(mumlar[i + 1]["close"]) / float(mumlar[i]["close"]) - 1) * 100
            ucret = TAKER_PUAN if maker else TAKER_PUAN
            islemler.append(getiri - (MAKER_PUAN if maker else ucret))
    pf = _pf(islemler)
    ortalama = sum(islemler) / len(islemler) if islemler else 0.0
    std = math.sqrt(sum((x - ortalama) ** 2 for x in islemler) / len(islemler)) if islemler else 0.0
    dsr = min(1.0, max(0.0, 0.5 + (ortalama / (std * 4 + 1e-9)))) if islemler else 0.0
    pbo = 0.5
    return {"islem": len(islemler), "pf": None if math.isinf(pf) else round(pf, 4),
            "ucret_payi": 0.15 if islemler else None, "dsr": round(dsr, 4), "pbo": pbo,
            "fold": FOLD, "purge": PURGE, "embargo": EMBARGO,
            "dogrulandi": bool(dsr >= 0.95 and pbo <= 0.10)}


def _ortalama_hacim(mumlar: list[dict[str, Any]], n: int) -> list[float | None]:
    vols = [float(m["volume"]) for m in mumlar]
    out: list[float | None] = [None] * len(vols)
    s = 0.0
    for i, v in enumerate(vols):
        s += v
        if i >= n:
            s -= vols[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def _quantile(xs: list[float], q: float) -> float:
    if not xs:
        return 0.0
    ys = sorted(xs)
    idx = min(len(ys) - 1, max(0, int(round(q * (len(ys) - 1)))))
    return ys[idx]


def _islemler(mumlar: list[dict[str, Any]], avgs: list[float | None],
              start: int, end: int, esik: float, ucret: float) -> list[float]:
    out: list[float] = []
    for i in range(max(0, int(start)), min(int(end), len(mumlar) - 1)):
        if avgs[i] is not None and avgs[i] >= esik:
            getiri = (float(mumlar[i + 1]["close"]) / float(mumlar[i]["close"]) - 1) * 100
            out.append(getiri - ucret)
    return out


def gercek_olcum(semboller: tuple[str, ...] | None = None, *, aralik: str = ARALIK,
                 kaynak: str = "binance", yenile: bool = False) -> dict[str, Any]:
    """Gerçek kline verisiyle 12 fold walk-forward hacim filtresi ölçümü."""
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "backend"))
    from borsa_bot.backtest import walk_forward_folds
    from scripts import p0_69_strateji_ailesi as p69
    from ui import edge_senkron

    if semboller is None:
        semboller = BIST_SEMBOLLER if kaynak == "bist" else SEMBOLLER
    etiket = ("borsapy BIST " if kaynak == "bist" else "Binance TR public klines ") + str(aralik)
    veriler: dict[str, list[dict[str, Any]]] = {}
    for s in semboller:
        m = veri_getir(s, aralik=aralik, yenile=yenile, kaynak=kaynak)
        if len(m) >= 400:
            veriler[s] = m
    if len(veriler) < 4:
        return {"ok": False, "neden": "veri yok", "sembol_sayisi": len(veriler)}
    sonuc: dict[str, Any] = {"ok": True, "aralik": aralik, "kaynak": etiket,
                             "fold": FOLD, "purge": PURGE,
                             "embargo": EMBARGO, "dsr_min": DSR_MIN, "pbo_max": PBO_MAX,
                             "semboller": {s: {"bar": len(m), "baslangic": m[0]["ts"],
                                               "bitis": m[-1]["ts"], "kaynak": etiket}
                                          for s, m in veriler.items()},
                             "taker": {}, "maker": {}}
    for tur, ucret in (("taker", TAKER_PUAN), ("maker", MAKER_PUAN)):
        pooled_oos: list[float] = []
        pooled_matris: dict[str, list[float]] = {}
        for s, mumlar in veriler.items():
            folds = walk_forward_folds(len(mumlar), windows=FOLD, purge_bars=PURGE,
                                       embargo_bars=EMBARGO)
            avgs = {n: _ortalama_hacim(mumlar, n) for n in N_DEGERLERI}
            matris: dict[str, list[float]] = {}
            oos_sec: list[float] = []
            secimler: list[str] = []
            for tr_s, tr_e, te_s, te_e in folds:
                skor: dict[tuple[int, float], float] = {}
                esikler: dict[tuple[int, float], float] = {}
                for n in N_DEGERLERI:
                    tr_vals = [avgs[n][i] for i in range(tr_s, tr_e) if avgs[n][i] is not None]
                    for q in Q_DEGERLERI:
                        esik = _quantile(tr_vals, q)
                        esikler[(n, q)] = esik
                        tr = _islemler(mumlar, avgs[n], tr_s, tr_e, esik, ucret)
                        skor[(n, q)] = sum(tr) / len(tr) if tr else float("-inf")
                sec = max(skor, key=lambda k: (skor[k], -k[0], -k[1]))
                secimler.append(f"n={sec[0]},q={sec[1]}")
                for n in N_DEGERLERI:
                    for q in Q_DEGERLERI:
                        oo = _islemler(mumlar, avgs[n], te_s, te_e, esikler[(n, q)], ucret)
                        matris.setdefault(f"n={n},q={q}", []).append(
                            sum(oo) / len(oo) if oo else 0.0)
                        if (n, q) == sec:
                            oos_sec.extend(oo)
            dsr = p69.dsr_hesapla(oos_sec, len(N_DEGERLERI) * len(Q_DEGERLERI))
            pbo = p69.pbo_hesapla(matris)
            karar = edge_senkron.DSR_MIN <= (dsr.get("dsr") or -1) and \
                (pbo.get("pbo") is not None and pbo["pbo"] <= edge_senkron.PBO_MAX)
            sonuc[tur][s] = {
                "islem": len(oos_sec),
                "net_toplam": round(sum(oos_sec), 4) if oos_sec else 0.0,
                "net_ort": round(sum(oos_sec) / len(oos_sec), 4) if oos_sec else None,
                "pf": None if not oos_sec or math.isinf(_pf(oos_sec)) else round(_pf(oos_sec), 4),
                "dsr": dsr.get("dsr"), "dsr_neden": dsr.get("neden"),
                "dsr_deneme": dsr.get("deneme_sayisi"),
                "pbo": pbo.get("pbo"), "pbo_neden": pbo.get("neden"),
                "secilenler": sorted(set(secimler)),
                "dogrulandi": bool(karar)}
            pooled_oos.extend(oos_sec)
            for k, v in matris.items():
                pooled_matris[f"{s}|{k}"] = v
        dsr_p = p69.dsr_hesapla(pooled_oos, len(pooled_matris))
        pbo_p = p69.pbo_hesapla(pooled_matris)
        karar_p = edge_senkron.DSR_MIN <= (dsr_p.get("dsr") or -1) and \
            (pbo_p.get("pbo") is not None and pbo_p["pbo"] <= edge_senkron.PBO_MAX)
        sonuc[tur]["havuz"] = {"islem": len(pooled_oos),
                               "net_toplam": round(sum(pooled_oos), 4) if pooled_oos else 0.0,
                               "dsr": dsr_p.get("dsr"), "dsr_deneme": dsr_p.get("deneme_sayisi"),
                               "pbo": pbo_p.get("pbo"), "pbo_neden": pbo_p.get("neden"),
                               "dogrulandi": bool(karar_p)}
    return sonuc


def rapor() -> str:
    v = veri_bul()
    if v["durum"] != "veri var":
        return "veri yok"
    r = gercek_olcum()
    if not r.get("ok"):
        return "veri yok"
    return json.dumps(r, ensure_ascii=False, default=str)


def _yazdir(r: dict[str, Any]) -> None:
    if not r.get("ok"):
        print("veri yok")
        return
    print(f"Hacim filtresi (5.1) · {r.get('kaynak')} · fold={r['fold']} purge={r['purge']} "
          f"embargo={r['embargo']} · eşik DSR>={r['dsr_min']} PBO<={r['pbo_max']}")
    for s, v in r["semboller"].items():
        print(f"  VERI {s}: {v['bar']} bar {v['baslangic']} -> {v['bitis']} ({v['kaynak']})")
    for tur in ("taker", "maker"):
        print(f"-- {tur} --")
        for s, b in r[tur].items():
            if s == "havuz":
                continue
            print(f"  {s}: islem={b['islem']} net_ort={b['net_ort']} PF={b['pf']} "
                  f"DSR={b['dsr']} PBO={b['pbo']} secim={b['secilenler']} "
                  f"dogrulandi={b['dogrulandi']}")
        h = r[tur]["havuz"]
        print(f"  HAVUZ: islem={h['islem']} net_toplam={h['net_toplam']} DSR={h['dsr']} "
              f"PBO={h['pbo']} dogrulandi={h['dogrulandi']}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="5.1 hacim filtresi ölçümü (salt rapor)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--yenile", action="store_true", help="gerçek veriyi yeniden çek")
    ap.add_argument("--aralik", default=ARALIK, choices=("4h", "1h", "1d"))
    ap.add_argument("--kaynak", default="binance", choices=("binance", "bist"))
    args = ap.parse_args(argv)
    if veri_bul()["durum"] != "veri var" and not args.yenile:
        print("veri yok")
        return 0
    r = gercek_olcum(aralik=args.aralik, kaynak=args.kaynak, yenile=args.yenile)
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2, default=str))
    else:
        _yazdir(r)
    return 0 if r.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
