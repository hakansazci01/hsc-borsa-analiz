"""WALK-FORWARD PARAMETRE OPTİMİZASYONU (hyperopt) — aşırı-uydurma korumalı.

Amaç: "en iyi parametre"yi TÜM veride seçip kendini kandırmak yerine,
eğitim diliminde seçip GÖRÜLMEMİŞ test diliminde ölçmek.

- Dilim: ilk %70 eğitim, kalan test (embargo ile arada boşluk).
- Her parametre kombinasyonu iki dilimde de değerlendirilir.
- Aşırı-uydurma işaretleri: eğitimde pozitif + testte negatif, veya
  eğitim birincisi test sıralamasında medyanın ALTINDA.
- Çoklu test uyarısı: test ortalaması + std'den "şans eseri en iyi" eşiği.
- Emir YOK, ağ YOK; verdict her zaman NO-GO (aday gösterse bile).

Kullanım:
    from ui import hyperopt
    r = hyperopt.tara(kapanislar, [{"n": 10}, {"n": 20}],
                      lambda p, dilim: backtest(p["n"], dilim))
"""
from __future__ import annotations

import math
import statistics
from collections.abc import Callable, Sequence
from typing import Any

Degerlendir = Callable[[dict[str, Any], Sequence[Any]], float]


def tara(veri: Sequence[Any], parametreler: list[dict[str, Any]],
         degerlendir: Degerlendir, *, egitim_orani: float = 0.7,
         embargo: int = 0) -> dict[str, Any]:
    """Parametre uzayını walk-forward tarar; OOS sonucu ve overfit bayrağı."""
    n = len(veri or [])
    oran = float(egitim_orani)
    if n < 20 or not (0.3 <= oran <= 0.9):
        return {"ok": False, "reason": "veri_yetersiz", "live_allowed": False}
    if not parametreler:
        return {"ok": False, "reason": "parametre_yok", "live_allowed": False}
    kesim = int(n * oran)
    emb = max(0, int(embargo))
    egitim = list(veri)[:kesim]
    test = list(veri)[kesim + emb:]
    if len(egitim) < 5 or len(test) < 5:
        return {"ok": False, "reason": "dilim_cok_kisa", "live_allowed": False}

    rows: list[dict[str, Any]] = []
    hatalar = 0
    for p in parametreler:
        try:
            eg = float(degerlendir(dict(p), egitim))
            tt = float(degerlendir(dict(p), test))
        except Exception:
            hatalar += 1
            continue
        if not (math.isfinite(eg) and math.isfinite(tt)):
            hatalar += 1
            continue
        rows.append({"params": dict(p), "egitim": round(eg, 4),
                     "test": round(tt, 4)})
    if not rows:
        return {"ok": False, "reason": "degerlendirme_hatasi",
                "hatalar": hatalar, "live_allowed": False}

    rows.sort(key=lambda r: r["egitim"], reverse=True)
    en_iyi = rows[0]
    testler = [r["test"] for r in rows]
    siralama = sorted(testler)
    oos_pct = (siralama.index(en_iyi["test"]) + 0.5) / len(siralama)
    ort = statistics.fmean(testler)
    sap = statistics.pstdev(testler) if len(testler) > 1 else 0.0
    sans_esigi = ort + sap * (1.0 if len(testler) > 1 else 0.0)
    overfit = bool(en_iyi["egitim"] > 0 and en_iyi["test"] <= 0) or (
        len(rows) >= 3 and oos_pct < 0.5)
    aday = bool(en_iyi["test"] > 0 and not overfit
                and en_iyi["test"] > sans_esigi)
    return {
        "ok": True, "verdict": "NO-GO", "go": False, "live_allowed": False,
        "n_trials": len(rows), "hatalar": hatalar,
        "kesim": kesim, "embargo": emb, "egitim_orani": oran,
        "rows": rows,
        "best_params": en_iyi["params"],
        "egitim_net": en_iyi["egitim"], "oos_net": en_iyi["test"],
        "oos_siralama_pct": round(oos_pct, 3),
        "test_ortalama": round(ort, 4), "sans_esigi": round(sans_esigi, 4),
        "overfit": overfit, "aday": aday,
        "uyari": ("OOS pozitif ve şans eşiğinin üzerinde; yine de tek dilim "
                  "kanıt değildir, NO-GO korunur." if aday else
                  "OOS kanıtı yok veya aşırı-uydurma işareti var; parametreyi "
                  "kullanma."),
        "not": "optimizasyon aday üretir; emir kapısını açmaz",
    }


def analiz() -> dict[str, Any]:
    return {"yontem": "walk-forward + embargo + çoklu test eşiği",
            "cikti": ["rows", "best_params", "oos_net", "overfit", "aday"],
            "verdict": "NO-GO", "live_allowed": False}


__all__ = ["Degerlendir", "tara", "analiz"]
