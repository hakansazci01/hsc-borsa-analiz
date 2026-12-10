"""MAKER vs TAKER icra ölçümü — dolum olasılığı ve ters seçim.

RSI(2) sinyali doğduğunda:
  - TAKER: kapanıştan hemen al (maliyet %0,5 tur).
  - MAKER: kapanışın 2 bp altına post-only limit koy; sonraki 3 barın en düşüğü
    değerse dol (giriş maker %0,1 + çıkış taker %0,2 = %0,3 tur). Değmezse işlem
    YOK (dolmama riski gerçek).
Çıkış ikisinde de aynı: %3 hedef veya 12 bar.
Amaç: düşük komisyon, kaçan işlem ve ters seçim (yalnızca fiyat düşerken dolma)
nedeniyle gerçekten kazanç sağlıyor mu? 3000 bar 1h, BTC/ETH, 6 blok.
Yalnızca ÖNERİ; emir/config yok.
"""
from __future__ import annotations

import json
import pathlib
import statistics
import sys

import numpy as np

ROOT = pathlib.Path(r"C:\Users\hakan\OneDrive\Desktop\al sat boto")
sys.path.insert(0, str(ROOT))

from ui import public_klines  # noqa: E402

import os

BARS = 3000
K = 6
INTERVAL = os.environ.get("HSC_MAKER_INTERVAL", "1h")
TAKER_COST = 0.50
MAKER_COST = 0.30
ENTRY = 10.0
TARGET = 3.0
HOLD = 12
OFFSET_BP = 2.0   # limit = kapanış × (1 − 0,0002)
FILL_BARS = 3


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


def simule(ohlc: np.ndarray, *, maker: bool) -> list[tuple[int, float]]:
    closes = ohlc[:, 3]  # open, high, low, close
    r2 = rsi(closes)
    trades: list[tuple[int, float]] = []
    i = 20
    while i < len(closes) - 1:
        if r2[i] >= ENTRY:
            i += 1
            continue
        if maker:
            limit = float(closes[i]) * (1 - OFFSET_BP / 10000.0)
            dolum = None
            for j in range(i + 1, min(i + 1 + FILL_BARS, len(closes))):
                if float(ohlc[j, 2]) <= limit:  # low
                    dolum = j
                    break
            if dolum is None:
                i += 1
                continue
            giris, bas, maliyet = limit, dolum, MAKER_COST
        else:
            giris, bas, maliyet = float(closes[i]), i, TAKER_COST
        en_iyi = 0.0
        for j in range(bas + 1, min(bas + HOLD + 1, len(closes))):
            en_iyi = max(en_iyi, (float(closes[j]) / giris - 1) * 100)
            if en_iyi >= TARGET or j == min(bas + HOLD, len(closes) - 1):
                trades.append((bas, en_iyi - maliyet))
                i = j + 1
                break
        else:
            i += 1
    return trades


def main() -> None:
    rapor = {"taker_cost": TAKER_COST, "maker_cost": MAKER_COST,
             "interval": INTERVAL, "offset_bp": OFFSET_BP,
             "fill_bars": FILL_BARS,
             "verdict": "ONERI", "live_allowed": False, "sonuclar": {}}
    for sym in ("BTCUSDT", "ETHUSDT"):
        rows = public_klines.fetch(sym, INTERVAL, total=BARS)
        # sütunlar: open, high, low, close
        ohlc = np.asarray([[float(x[1]), float(x[2]), float(x[3]),
                            float(x[4])] for x in rows])
        tak = simule(ohlc, maker=False)
        mak = simule(ohlc, maker=True)
        blok = len(rows) // K

        def bloklar(tr):
            out = []
            for b in range(K):
                bas, bit = b * blok, (b + 1) * blok if b < K - 1 else len(rows)
                sec = [x for i, x in tr if bas <= i < bit]
                out.append(round(sum(sec), 2))
            return out

        tb, mb = bloklar(tak), bloklar(mak)
        tnet = [x for _, x in tak]
        mnet = [x for _, x in mak]
        rapor["sonuclar"][sym] = {
            "taker": {"islem": len(tnet), "toplam": round(sum(tnet), 2),
                      "ort": round(statistics.mean(tnet), 3) if tnet else 0,
                      "isabet": round(sum(1 for x in tnet if x > 0) / len(tnet), 3) if tnet else 0,
                      "bloklar": tb, "pozitif_blok": sum(1 for x in tb if x > 0)},
            "maker": {"islem": len(mnet), "toplam": round(sum(mnet), 2),
                      "ort": round(statistics.mean(mnet), 3) if mnet else 0,
                      "isabet": round(sum(1 for x in mnet if x > 0) / len(mnet), 3) if mnet else 0,
                      "bloklar": mb, "pozitif_blok": sum(1 for x in mb if x > 0)},
            "dolum_orani": round(len(mnet) / len(tnet), 3) if tnet else None,
        }
        s = rapor["sonuclar"][sym]
        print(f"== {sym} ==")
        for ad in ("taker", "maker"):
            x = s[ad]
            print(f"   {ad:6} islem={x['islem']:3} toplam={x['toplam']:8.2f} "
                  f"ort={x['ort']:7.3f} isabet={x['isabet']:.2f} "
                  f"pozitif_blok={x['pozitif_blok']}/{K}")
        print(f"   maker dolum oranı: {s['dolum_orani']}")
    out = ROOT / "users" / "maker_execution.json"
    out.write_text(json.dumps(rapor, ensure_ascii=False, indent=2), encoding="utf-8")
    print("yazildi:", out)


if __name__ == "__main__":
    main()
