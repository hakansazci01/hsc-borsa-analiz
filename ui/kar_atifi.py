"""KÂR ATIF ANALİZİ — kayıplar nereden geliyor? (salt okunur)

Kâğıt motorun hash zincirli defterindeki SAT satırlarını gruplar:
çıkış nedeni, strateji ve sembol bazında işlem sayısı, toplam/ortalama net,
kazanma oranı, beklenti (expectancy), kâr faktörü ve kâr yakalama
(net / MFE). Tanı listesi en büyük kayıp kaynaklarını işaretler.

Emir göndermez, kapıyı açmaz: verdict her zaman NO-GO.
"""
from __future__ import annotations

import pathlib
from typing import Any

from ui import strateji_karnesi as sk

MIN_GRUP = 10       # tanı için en az örnek
KAYIP_ESIK = -5.0   # toplam net% bu değerin altındaysa "kayıp kaynağı"


def _grup(netler: list[float]) -> dict[str, Any]:
    n = len(netler)
    if not n:
        return {"n": 0}
    kaz = [x for x in netler if x > 0]
    kay = [x for x in netler if x < 0]
    toplam = sum(netler)
    return {
        "n": n,
        "toplam_pct": round(toplam, 2),
        "ort_pct": round(toplam / n, 3),
        "kazanma": round(len(kaz) / n, 3),
        "ort_kazanc_pct": round(sum(kaz) / len(kaz), 3) if kaz else 0.0,
        "ort_kayip_pct": round(sum(kay) / len(kay), 3) if kay else 0.0,
        "beklenti_pct": round(toplam / n, 3),
        "kar_faktoru": (round(sum(kaz) / abs(sum(kay)), 3) if kay else None),
    }


def _gruplar(satirlar: list[dict[str, Any]], alan: str) -> dict[str, dict[str, Any]]:
    g: dict[str, list[float]] = {}
    for r in satirlar:
        ad = str(r.get(alan) or ("genel" if alan == "strategy" else "?"))
        if alan == "reason":       # 'rsi2_rev:8 bar süre doldu' -> 'rsi2_rev'
            ad = ad.split(":", 1)[0]
        g.setdefault(ad, []).append(float(r.get("net_pct") or 0))
    return {k: _grup(v) for k, v in
            sorted(g.items(), key=lambda x: sum(x[1]))}


def ozet(yol: pathlib.Path | None = None) -> dict[str, Any]:
    satirlar = sk._oku(yol)
    netler = [float(r.get("net_pct") or 0) for r in satirlar]
    genel = _grup(netler)
    mfe = [float(r.get("mfe_pct") or 0) for r in satirlar]
    mae = [float(r.get("mae_pct") or 0) for r in satirlar]
    yakalama = None
    poz_mfe = sum(x for x in mfe if x > 0)
    if poz_mfe > 0:
        yakalama = round(sum(netler) / poz_mfe, 3)
    gruplar = {alan: _gruplar(satirlar, alan)
               for alan in ("reason", "strategy", "symbol")}
    tani: list[str] = []
    for alan, ad in (("reason", "çıkış nedeni"), ("strategy", "strateji"),
                     ("symbol", "sembol")):
        for k, v in gruplar[alan].items():
            if v["n"] >= MIN_GRUP and v["toplam_pct"] <= KAYIP_ESIK:
                tani.append(f"{ad}={k}: {v['n']} işlem, toplam %{v['toplam_pct']:+.2f}, "
                            f"beklenti %{v['beklenti_pct']:+.3f}")
    return {
        "ok": True, "verdict": "NO-GO", "live_allowed": False, "go": False,
        "islem": genel["n"],
        "genel": genel,
        "ort_mae_pct": round(sum(mae) / len(mae), 3) if mae else 0.0,
        "ort_mfe_pct": round(sum(mfe) / len(mfe), 3) if mfe else 0.0,
        "kar_yakalama": yakalama,
        "gruplar": gruplar,
        "tani": tani[:10],
        "not": "atif analizi tanısaldır; emir üretmez, kapıyı açmaz",
    }


def analiz() -> dict[str, Any]:
    return {"kaynak": "users/olasilik_motor_ledger.jsonl (SAT satırları)",
            "min_grup": MIN_GRUP, "kayip_esik_pct": KAYIP_ESIK,
            "verdict": "NO-GO", "live_allowed": False}


__all__ = ["MIN_GRUP", "KAYIP_ESIK", "ozet", "analiz"]
