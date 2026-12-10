"""RSI(2) varyant yarışı — hangi geliştirme OOS'u iyileştiriyor?

3000 bar 4h BTC/ETH, %0,5 tur maliyeti, 6 purged blok. Yalnızca ÖNERİ:
kazanan varyant rapora yazılır; emir/config yok.
"""
from __future__ import annotations

import json
import os
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(r"C:\Users\hakan\OneDrive\Desktop\al sat boto")
sys.path.insert(0, str(ROOT))

from ui import public_klines  # noqa: E402

COST = float(os.environ.get("HSC_TEST_COST_PCT", "0.50"))
INTERVAL = os.environ.get("HSC_VAR_INTERVAL", "4h")
K = 6
BARS = 3000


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


def sma(a: np.ndarray, n: int) -> np.ndarray:
    return np.asarray([a[max(0, i - n + 1):i + 1].mean() for i in range(len(a))])


def run(closes: np.ndarray, *, entry: float = 10.0, target: float = 2.0,
        bars: int = 8, trend: int | None = None,
        stop: float | None = None) -> list[tuple[int, float]]:
    r2 = rsi(closes, 2)
    tline = sma(closes, trend) if trend else None
    trades: list[tuple[int, float]] = []
    i = 20
    while i < len(closes) - 1:
        if r2[i] < entry and (tline is None or closes[i] > tline[i]):
            giris = float(closes[i])
            en_iyi = en_kotu = 0.0
            kapandi = False
            for j in range(i + 1, min(i + bars + 1, len(closes))):
                ret = (float(closes[j]) / giris - 1) * 100
                en_iyi, en_kotu = max(en_iyi, ret), min(en_kotu, ret)
                if stop is not None and en_kotu <= -float(stop):
                    trades.append((i, en_kotu - COST))
                    i = j + 1
                    kapandi = True
                    break
                if en_iyi >= target or j == min(i + bars, len(closes) - 1):
                    trades.append((i, en_iyi - COST))
                    i = j + 1
                    kapandi = True
                    break
            if not kapandi:
                i += 1
        else:
            i += 1
    return trades


VARIANTS = {
    "temel 10/2/8": {},
    "trend SMA200": {"trend": 200},
    "stop %3": {"stop": 3.0},
    "hedef %3 / 12 bar": {"target": 3.0, "bars": 12},
    "giris RSI<5": {"entry": 5.0},
    "trend + stop": {"trend": 200, "stop": 3.0},
    "trend + hedef3": {"trend": 200, "target": 3.0, "bars": 12},
}


def main() -> None:
    rapor = {"cost_pct": COST, "bars": BARS, "interval": INTERVAL,
             "verdict": "ONERI", "live_allowed": False, "sonuclar": {}}
    for sym in ("BTCUSDT", "ETHUSDT"):
        closes = np.asarray([float(x[4]) for x in public_klines.fetch(sym, INTERVAL, total=BARS)])
        blok = len(closes) // K
        satirlar = []
        for ad, kw in VARIANTS.items():
            toplam = 0.0
            poz = 0
            alfa = 0.0
            for b in range(K):
                bas, bit = b * blok, (b + 1) * blok if b < K - 1 else len(closes)
                dilim = closes[max(0, bas - 21):bit]
                tr = run(dilim, **kw)
                kabul = [x for i, x in tr if bas <= max(0, bas - 21) + i < bit - 8]
                net = sum(kabul)
                bh = (float(closes[bit - 1]) / float(closes[bas]) - 1) * 100
                toplam += net
                alfa += net - bh
                poz += 1 if net > 0 else 0
            satirlar.append({"varyant": ad, "toplam": round(toplam, 2),
                             "pozitif_blok": poz, "alfa": round(alfa, 2)})
        satirlar.sort(key=lambda x: x["toplam"], reverse=True)
        rapor["sonuclar"][sym] = satirlar
        print(f"== {sym} ==")
        for x in satirlar:
            print(f"   {x['varyant']:18} toplam={x['toplam']:8.2f} "
                  f"alfa={x['alfa']:8.2f} pozitif_blok={x['pozitif_blok']}/{K}")
    out = ROOT / "users" / "strategy_variants.json"
    out.write_text(json.dumps(rapor, ensure_ascii=False, indent=2), encoding="utf-8")
    print("yazildi:", out)


if __name__ == "__main__":
    main()
