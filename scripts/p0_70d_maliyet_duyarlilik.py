"""P0-70d — maliyet duyarlılığı: taker %0,20 / maker %0,10 senaryosu.

KARAR DEĞİL, ÖLÇÜM: hangi oranın esas alınacağı Hakan'ın kararı. Aynı gerçek
veri (Binance TR), aynı 12 fold walk-forward (purge 30, embargo 3) ve aynı
strateji ızgarası; yalnız komisyon oranı değişir. Eşik değişmez, yayın yok.

Tur maliyeti `ui.fee_model.from_config` ile hesaplanır:
  2×komisyon + spread + 2×slippage
  taker %0,15 → 0,60 puan · taker %0,20 → 0,70 puan
  maker %0,10 → 0,40 puan (iki senaryoda da aynı)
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
from scripts import p0_70c_trend_12fold as p70c  # noqa: E402
from ui import fee_model  # noqa: E402

FOLD = 12
SENARYOLAR = {
    "taker_0.15": {"commission_pct": 0.0015, "maker_commission_pct": 0.0010},
    "taker_0.20": {"commission_pct": 0.0020, "maker_commission_pct": 0.0010},
}


def tur_maliyetleri(ayar: dict[str, float]) -> dict[str, float]:
    """Komisyon ayarından tur maliyetleri (puan)."""
    m = fee_model.from_config({"risk": {
        **ayar, "spread_pct": 0.001, "slippage_pct": 0.001}})
    return {"taker_puan": round(float(m["round_trip_taker_pct"]) * 100, 6),
            "maker_puan": round(float(m["round_trip_maker_pct"]) * 100, 6)}


def satir(ad: str, senaryo: str, maliyet: float,
          b: dict[str, Any], veri: dict[str, Any]) -> dict[str, Any]:
    o = (b.get("ozet") or {}).get("oos") or {}
    d, p, k = b.get("dsr") or {}, b.get("pbo") or {}, b.get("karar") or {}
    return {"veri": veri.get("sembol"), "hipotez": ad, "senaryo": senaryo,
            "maliyet_puan": maliyet, "fold": b.get("fold_sayisi"),
            "oos_pf": o.get("profit_factor"), "islem": o.get("islem"),
            "dsr": d.get("dsr"), "pbo": p.get("pbo"),
            "ucret_payi": p70b.ucret_payi(o), "karar": k.get("karar")}


def kosum(df: pd.DataFrame, sembol: str) -> list[dict[str, Any]]:
    veri = {"sembol": sembol, "bar": len(df)}
    out: list[dict[str, Any]] = []
    for senaryo, ayar in SENARYOLAR.items():
        m = tur_maliyetleri(ayar)
        out.append(satir("trend_taker", senaryo, m["taker_puan"],
                         p70.kosum(df, cost_pct=m["taker_puan"], windows=FOLD), veri))
        out.append(satir("trend_maker_giris", senaryo, m["maker_puan"],
                         p70.kosum(df, cost_pct=m["maker_puan"], windows=FOLD), veri))
    return out


def kosum_hepsi(veriler: dict[str, pd.DataFrame]) -> dict[str, Any]:
    satirlar: list[dict[str, Any]] = []
    for sembol, df in veriler.items():
        satirlar.extend(kosum(df, sembol))
    return {"ok": True, "fold": FOLD, "satirlar": satirlar,
            "maliyetler": {k: tur_maliyetleri(v) for k, v in SENARYOLAR.items()}}


def yazdir(s: dict[str, Any]) -> None:
    print(f"12 fold · maliyetler: {s['maliyetler']}")
    print("| veri | hipotez | senaryo | maliyet | OOS PF | işlem | DSR | PBO | ücret payı | karar |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for r in s["satirlar"]:
        print(f"| {r['veri']} | {r['hipotez']} | {r['senaryo']} | {r['maliyet_puan']} | "
              f"{r['oos_pf']} | {r['islem']} | {r['dsr']} | {r['pbo']} | "
              f"{r['ucret_payi']} | {r['karar']} |")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="P0-70d maliyet duyarlılığı")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        veriler = {
            "BTCTRY": p70.veri_cek(parca=6, aralik="4h", sembol="BTCTRY"),
            "ETH_TRY": p70.veri_cek(parca=6, aralik="4h", sembol="ETH_TRY"),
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
