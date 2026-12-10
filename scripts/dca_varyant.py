"""DCA varyant yarışı — popüler şablon gerçekten kazanıyor mu?

3000 bar, BTC/ETH, 6 purged blok. Taker (%0,5) ve maker-üstün (%0,2) maliyetle.
Yalnızca ÖNERİ: hiçbir ayar uygulanmaz.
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

INTERVAL = os.environ.get("HSC_DCA_INTERVAL", "4h")
BARS = 3000
K = 6


def dca(closes: np.ndarray, *, her: int = 6, hedef: float = 3.0,
        maliyet: float = 0.50) -> list[tuple[int, float]]:
    adet = 0.0
    toplam = 0.0
    trades: list[tuple[int, float]] = []
    for i in range(20, len(closes)):
        if (i - 20) % her == 0:
            adet += 1.0
            toplam += float(closes[i])
            continue
        if adet > 0:
            ort = toplam / adet
            if float(closes[i]) >= ort * (1 + hedef / 100.0):
                trades.append((i, (float(closes[i]) / ort - 1) * 100 - maliyet))
                adet, toplam = 0.0, 0.0
    if adet > 0:
        trades.append((len(closes) - 1,
                       (float(closes[-1]) / (toplam / adet) - 1) * 100 - maliyet))
    return trades


VARIANTS = {
    "her6 / hedef%3": {"her": 6, "hedef": 3.0},
    "her12 / hedef%3": {"her": 12, "hedef": 3.0},
    "her6 / hedef%5": {"her": 6, "hedef": 5.0},
    "her24 / hedef%5": {"her": 24, "hedef": 5.0},
    "her6 / hedef%2": {"her": 6, "hedef": 2.0},
}


def main() -> None:
    rapor = {"interval": INTERVAL, "bars": BARS, "verdict": "ONERI",
             "live_allowed": False, "sonuclar": {}}
    for maliyet in (0.50, 0.20):
        for sym in ("BTCUSDT", "ETHUSDT"):
            closes = np.asarray([float(x[4]) for x in
                                 public_klines.fetch(sym, INTERVAL, total=BARS)])
            blok = len(closes) // K
            satirlar = []
            for ad, kw in VARIANTS.items():
                toplam = 0.0
                alfa = 0.0
                poz = 0
                islem = 0
                for b in range(K):
                    bas = b * blok
                    bit = (b + 1) * blok if b < K - 1 else len(closes)
                    dilim = closes[max(0, bas - 21):bit]
                    tr = dca(dilim, maliyet=maliyet, **kw)
                    kabul = [x for i, x in tr if bas <= max(0, bas - 21) + i < bit]
                    net = sum(kabul)
                    bh = (float(closes[bit - 1]) / float(closes[bas]) - 1) * 100
                    toplam += net
                    alfa += net - bh
                    poz += 1 if net > 0 else 0
                    islem += len(kabul)
                satirlar.append({"varyant": ad, "islem": islem,
                                 "toplam": round(toplam, 2),
                                 "alfa": round(alfa, 2), "pozitif_blok": poz})
            satirlar.sort(key=lambda x: x["toplam"], reverse=True)
            rapor["sonuclar"][f"{sym}@{maliyet}"] = satirlar
            print(f"== {sym} maliyet %{maliyet} ==")
            for x in satirlar:
                print(f"   {x['varyant']:16} islem={x['islem']:3} "
                      f"toplam={x['toplam']:8.2f} alfa={x['alfa']:8.2f} "
                      f"pozitif_blok={x['pozitif_blok']}/{K}")
    out = ROOT / "users" / "dca_variants.json"
    out.write_text(json.dumps(rapor, ensure_ascii=False, indent=2), encoding="utf-8")
    print("yazildi:", out)


if __name__ == "__main__":
    main()
