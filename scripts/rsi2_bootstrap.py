"""RSI(2) 4h getirilerinin bootstrap güven aralığı.

Soru: maliyet sonrası işlem başına ortalama getiri gerçekten > 0 mı, yoksa
şans mı? 3000 bar 4h, hedef %3 / 12 bar, maliyet %0,5. 5000 yeniden örneklem.
Yalnızca ÖNERİ.
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(r"C:\Users\hakan\OneDrive\Desktop\al sat boto")
sys.path.insert(0, str(ROOT))

from ui import public_klines  # noqa: E402

COST = 0.50
ENTRY, TARGET, BARS = 10.0, 3.0, 12
N_BOOT = 5000


def rsi(a: np.ndarray, n: int = 2) -> np.ndarray:
    out = np.full(len(a), 50.0)
    ag = al = 0.0
    for i in range(1, len(a)):
        d = a[i] - a[i - 1]
        g, l = max(d, 0.0), max(-d, 0.0)
        if i == 1:
            ag, al = g, l
        else:
            ag = (ag * (n - 1) + g) / n
            al = (al * (n - 1) + l) / n
        out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def trades(closes: np.ndarray) -> list[float]:
    r2 = rsi(closes)
    out: list[float] = []
    i = 20
    while i < len(closes) - 1:
        if r2[i] < ENTRY:
            giris = float(closes[i])
            best = 0.0
            for j in range(i + 1, min(i + BARS + 1, len(closes))):
                best = max(best, (float(closes[j]) / giris - 1) * 100)
                if best >= TARGET or j == min(i + BARS, len(closes) - 1):
                    out.append(best - COST)
                    i = j + 1
                    break
            else:
                i += 1
        else:
            i += 1
    return out


def main() -> None:
    rng = np.random.default_rng(42)
    rapor = {"cost_pct": COST, "bootstrap": N_BOOT, "verdict": "ONERI",
             "live_allowed": False, "sonuclar": {}}
    for sym in ("BTCUSDT", "ETHUSDT"):
        closes = np.asarray([float(x[4]) for x in public_klines.fetch(sym, "4h", total=3000)])
        tr = np.asarray(trades(closes))
        if len(tr) < 10:
            rapor["sonuclar"][sym] = {"error": "az islem", "n": len(tr)}
            continue
        ortalamalar = np.asarray([
            rng.choice(tr, size=len(tr), replace=True).mean()
            for _ in range(N_BOOT)
        ])
        alt, ust = np.percentile(ortalamalar, [2.5, 97.5])
        p_pozitif = float((ortalamalar > 0).mean())
        sonuc = {
            "n": int(len(tr)),
            "ort_pct": round(float(tr.mean()), 4),
            "toplam_pct": round(float(tr.sum()), 2),
            "ci95_alt": round(float(alt), 4),
            "ci95_ust": round(float(ust), 4),
            "p_ortalama_pozitif": round(p_pozitif, 4),
            "isabet": round(float((tr > 0).mean()), 4),
        }
        rapor["sonuclar"][sym] = sonuc
        print(sym, json.dumps(sonuc, ensure_ascii=False))
    out = ROOT / "users" / "rsi2_bootstrap.json"
    out.write_text(json.dumps(rapor, ensure_ascii=False, indent=2), encoding="utf-8")
    print("yazildi:", out)


if __name__ == "__main__":
    main()
