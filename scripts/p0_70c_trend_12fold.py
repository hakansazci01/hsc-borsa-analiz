"""P0-70 devamı — trend takibini 12 fold ve İKİNCİ veri (ETH_TRY) ile doğrula.

Aynı gerçek kaynak ailesi (Binance TR klines), aynı maliyet modeli
(taker tur 0,60 / maker tur 0,40 puan), aynı walk-forward (purge 30, embargo 3).
Fark: (a) daha uzun geçmiş → **12 fold**, (b) bağımsız ikinci sembol **ETH_TRY**.

Eşik değişmez: DSR ≥ 0,95 ve PBO ≤ 0,10. Parametre YAYINLANMAZ.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from scripts import p0_70_trend_dogrulama as p70  # noqa: E402
from scripts import p0_70b_trend_varyant as p70b  # noqa: E402

FOLD = 12
TAKER = 0.60
MAKER = 0.40


def ozet_satiri(ad: str, b: dict[str, Any], veri: dict[str, Any]) -> dict[str, Any]:
    """Tek ölçümü rapor satırına çevir (istenen tüm alanlar)."""
    o = (b.get("ozet") or {}).get("oos") or {}
    d = b.get("dsr") or {}
    p = b.get("pbo") or {}
    k = b.get("karar") or {}
    return {"ad": ad, "sembol": veri.get("sembol"), "bar": veri.get("bar"),
            "fold": b.get("fold_sayisi"), "oos_pf": o.get("profit_factor"),
            "islem": o.get("islem"), "dsr": d.get("dsr"), "pbo": p.get("pbo"),
            "ucret_payi": p70b.ucret_payi(o),
            "net_toplam": o.get("net_toplam_puan"),
            "karar": k.get("karar"), "neden": k.get("neden")}


def kosum(df: pd.DataFrame, sembol: str) -> dict[str, Any]:
    return {
        "veri": {"sembol": sembol, "bar": len(df),
                 "baslangic": str(df.index[0]), "bitis": str(df.index[-1])},
        "taker": p70.kosum(df, cost_pct=TAKER, windows=FOLD),
        "maker": p70.kosum(df, cost_pct=MAKER, windows=FOLD),
    }


def kosum_hepsi(veriler: dict[str, pd.DataFrame]) -> dict[str, Any]:
    olcumler = []
    for sembol, df in veriler.items():
        r = kosum(df, sembol)
        for tur in ("taker", "maker"):
            olcumler.append(ozet_satiri(f"{sembol}-{tur}", r[tur], r["veri"]))
    return {"ok": True, "fold": FOLD, "olcumler": olcumler}


def yazdir(s: dict[str, Any]) -> None:
    print(f"8+ fold doğrulama · fold={s['fold']} · eşik DSR>=0.95, PBO<=0.10")
    print("| ölçüm | bar | fold | OOS PF | işlem | DSR | PBO | ücret payı | karar |")
    print("|---|---|---|---|---|---|---|---|---|")
    for r in s["olcumler"]:
        print(f"| {r['ad']} | {r['bar']} | {r['fold']} | {r['oos_pf']} | "
              f"{r['islem']} | {r['dsr']} | {r['pbo']} | {r['ucret_payi']} | "
              f"{r['karar']} |")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="P0-70c trend 12 fold + ikinci veri")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        veriler = {
            "BTCTRY": p70.veri_cek(parca=10, aralik="4h", sembol="BTCTRY"),
            "ETH_TRY": p70.veri_cek(parca=7, aralik="4h", sembol="ETH_TRY"),
        }
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "neden": f"veri_cekilemedi: {exc}"},
                         ensure_ascii=False))
        return 1
    s = kosum_hepsi(veriler)
    if args.json:
        print(json.dumps(s, ensure_ascii=False, indent=2, default=str))
    else:
        yazdir(s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
