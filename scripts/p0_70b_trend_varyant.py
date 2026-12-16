"""P0-70 devamı — trend takibinin iki yeni ölçümü (parametre YAYINLANMAZ).

Aynı gerçek veri (Binance TR BTCTRY 4h), aynı 8 fold walk-forward ve aynı
maliyet modeli (taker tur 0,60 / maker tur 0,40 puan) kullanılır.

(a) ``maker``  : trend takibi, maker giriş varsayımı → tur maliyeti 0,40 puan
                 (taker 0,60 duyarlılık olarak ayrıca raporlanır).
(b) ``uzun``   : daha uzun tutma ufku / düşük işlem sayısı → izleyen stop daha
                 geniş (ATR ×2,5/3,5) ve en az ``min_hold`` bar tutma.

DSR/PBO formülleri P0-69/P0-70 ile aynı: ``ui.edge_senkron.deflated_sharpe`` ve
``cscv_pbo``. Eşik DSR ≥ 0,95 ve PBO ≤ 0,10; geçmezse "geçmedi".
Hiçbir dosyaya parametre yazmaz, emir göndermez.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from scripts import p0_69_strateji_ailesi as p69  # noqa: E402
from scripts import p0_70_trend_dogrulama as p70  # noqa: E402

TAKER = 0.60
MAKER = 0.40
A_ATR = (2.0, 3.0)
B_ATR = (2.5, 3.5)
B_HOLD = (20, 40)


def maliyet(tur: str) -> float:
    """Bilinmeyen/boş tür muhafazakâr: taker."""
    return MAKER if str(tur).strip().lower() == "maker" else TAKER


def simule_trend_uzun(close: np.ndarray, atr: np.ndarray, sinyal: np.ndarray,
                      atr_mult: float, *, min_hold: int, cost_pct: float,
                      start: int = 0, end: int | None = None) -> list[float]:
    """Uzun ufuk: en az ``min_hold`` bar; çıkış yalnız izleyen stop."""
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
        if (i - poz["bar"]) < int(min_hold):
            continue
        poz["stop"] = max(poz["stop"],
                         poz["peak"] - float(atr_mult) * float(atr[i]))
        if c <= poz["stop"]:
            p69._kapat(netler, poz["giris"], c, float(cost_pct))
            poz = None
    if poz is not None and end > start:
        p69._kapat(netler, poz["giris"], float(close[end - 1]), float(cost_pct))
    return netler


def _kombolar(varyant: str) -> list[tuple]:
    if varyant == "maker":
        return [(k, u, a) for (k, u) in p69.B_MA for a in A_ATR]
    return [(k, u, a, h) for (k, u) in p69.B_MA for a in B_ATR for h in B_HOLD]


def _calistir(varyant: str, k: tuple, close, atr, sinyaller, cost: float,
              start: int, end: int) -> list[float]:
    if varyant == "maker":
        return p69.simule_trend(close, atr, sinyaller[(k[0], k[1])], k[2],
                                cost_pct=cost, start=start, end=end)
    return simule_trend_uzun(close, atr, sinyaller[(k[0], k[1])], k[2],
                             min_hold=k[3], cost_pct=cost, start=start, end=end)


def ucret_payi(ozet: dict[str, Any]) -> float | None:
    """Ücretin brüt sonuç içindeki payı (|net| + ücret)."""
    try:
        ucret = abs(float(ozet.get("ucret_toplam_puan") or 0))
        net = abs(float(ozet.get("net_toplam_puan") or 0))
    except (TypeError, ValueError):
        return None
    return round(ucret / (ucret + net), 4) if (ucret + net) > 0 else None


def kosum(df: pd.DataFrame, *, varyant: str, cost_pct: float) -> dict[str, Any]:
    close = df["Close"].astype(float).to_numpy()
    atr = p69.p026._atr(df)
    sinyaller = {ma: p69.trend_sinyalleri(close, ma[0], ma[1]) for ma in p69.B_MA}
    kombolar = _kombolar(varyant)
    folds = p70.foldlari(len(df))
    egitim_all: list[float] = []
    oos_all: list[float] = []
    per_konfig: dict[str, list[float]] = {}
    tablo: list[dict[str, Any]] = []
    secilenler: list[str] = []
    for fi, (tr_s, tr_e, te_s, te_e) in enumerate(folds):
        skor: dict[tuple, float] = {}
        for k in kombolar:
            tr = _calistir(varyant, k, close, atr, sinyaller, cost_pct, tr_s, tr_e)
            skor[k] = float(np.mean(tr)) if tr else float("-inf")
        sec = max(kombolar, key=lambda k: (skor[k], -k[0], -k[1], -k[2]))
        e = _calistir(varyant, sec, close, atr, sinyaller, cost_pct, tr_s, tr_e)
        o = _calistir(varyant, sec, close, atr, sinyaller, cost_pct, te_s, te_e)
        egitim_all.extend(e)
        oos_all.extend(o)
        for k in kombolar:
            per_konfig.setdefault(str(k), []).extend(
                _calistir(varyant, k, close, atr, sinyaller, cost_pct, te_s, te_e))
        oe, oo = p69.ozet_detay(e, cost_pct), p69.ozet_detay(o, cost_pct)
        secilenler.append(str(sec))
        tablo.append({"fold": fi + 1, "egitim_aralik": [tr_s, tr_e],
                      "oos_aralik": [te_s, te_e], "secilen": str(sec),
                      "egitim_islem": oe.get("islem", 0),
                      "egitim_net_ort": oe.get("ortalama_net"),
                      "oos_islem": oo.get("islem", 0),
                      "oos_net_ort": oo.get("ortalama_net"),
                      "oos_pf": oo.get("profit_factor")})
    dsr = p69.dsr_hesapla(oos_all, len(kombolar))
    pbo = p69.pbo_hesapla(per_konfig)
    ozet = p69.ozet_detay(oos_all, cost_pct)
    return {"varyant": varyant, "cost_pct": cost_pct, "fold": len(folds),
            "kombinasyon": len(kombolar), "tablo": tablo,
            "secilenler": secilenler,
            "secim_sabit": len(set(secilenler)) == 1 if secilenler else None,
            "dsr": dsr, "pbo": pbo, "ozet": ozet,
            "ucret_payi": ucret_payi(ozet),
            "karar": p70.karar(dsr.get("dsr"), pbo.get("pbo"))}


def kosum_hepsi(df: pd.DataFrame) -> dict[str, Any]:
    idx = pd.to_datetime(df.index)
    return {"ok": True, "veri": {"kaynak": p70.KAYNAK, "bar": len(df),
                                 "baslangic": str(idx[0]), "bitis": str(idx[-1])},
            "olcumler": [kosum(df, varyant="maker", cost_pct=MAKER),
                         kosum(df, varyant="maker", cost_pct=TAKER),
                         kosum(df, varyant="uzun", cost_pct=TAKER)]}


def yazdir(s: dict[str, Any]) -> None:
    v = s["veri"]
    print(f"VERI: {v['kaynak']} · {v['bar']} bar · {v['baslangic']} → {v['bitis']}")
    for b in s["olcumler"]:
        print(f"\n== {b['varyant']} cost={b['cost_pct']:.2f} · {b['fold']} fold "
              f"· {b['kombinasyon']} kombinasyon · seçim sabit={b['secim_sabit']} ==")
        for r in b["tablo"]:
            print(f"  F{r['fold']}: OOS {r['oos_aralik']} n={r['oos_islem']} "
                  f"net={r['oos_net_ort']} PF={r['oos_pf']} · {r['secilen']}")
        d, p, k, o = b["dsr"], b["pbo"], b["karar"], b["ozet"]
        print(f"  OOS PF={o['profit_factor']} işlem={o['islem']} "
              f"ücret payı={b['ucret_payi']} net={o['net_toplam_puan']}")
        print(f"  DSR={d['dsr']} PBO={p['pbo']} → {k['karar']} [{k['neden']}]")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="P0-70b trend varyantları")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--parca", type=int, default=6)
    args = ap.parse_args(argv)
    try:
        df = p70.veri_cek(parca=args.parca, aralik="4h")
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "neden": f"veri_cekilemedi: {exc}"},
                         ensure_ascii=False))
        return 1
    s = kosum_hepsi(df)
    if args.json:
        print(json.dumps(s, ensure_ascii=False, indent=2, default=str))
    else:
        yazdir(s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
