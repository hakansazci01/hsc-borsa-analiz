"""RSI(2) dayanıklılık testi: çoklu ardışık blok (walk-forward benzeri).

Tek 70/30 bölmesi şans olabilir. 3000 bar 1h gerçek Binance verisini 6 bloğa
bölüp her blokta aynı parametreyi (RSI<10, %2 hedef, 8 bar) koşturur ve
blok bazında net + BTC tutma ile karşılaştırır. Yalnızca ÖNERİ üretir.
"""
from __future__ import annotations

import json
import os
import pathlib
import sys
import time

import numpy as np

ROOT = pathlib.Path(r"C:\Users\hakan\OneDrive\Desktop\al sat boto")
sys.path.insert(0, str(ROOT))

from ui import public_klines  # noqa: E402

COST_PCT = float(os.environ.get("HSC_TEST_COST_PCT", "0.20"))
INTERVAL = os.environ.get("HSC_TEST_INTERVAL", "1h")
TOTAL_BARS = int(os.environ.get("HSC_TEST_BARS", "3000"))
ENTRY, TARGET, BARS = 10.0, 2.0, 8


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


def rsi2_trades(closes: np.ndarray) -> list[tuple[int, float]]:
    """(giriş indeksi, net%) listesi."""
    r2 = rsi(closes)
    trades: list[tuple[int, float]] = []
    i = 20
    while i < len(closes) - 1:
        if r2[i] < ENTRY:
            entry = float(closes[i])
            best = 0.0
            for j in range(i + 1, min(i + BARS + 1, len(closes))):
                best = max(best, (float(closes[j]) / entry - 1) * 100)
                if best >= TARGET or j == min(i + BARS, len(closes) - 1):
                    trades.append((i, best - COST_PCT))
                    i = j + 1
                    break
            else:
                i += 1
        else:
            i += 1
    return trades


def main() -> None:
    k = 6
    rapor = {"tarih": time.strftime("%Y-%m-%dT%H:%M:%S"), "blok_sayisi": k,
             "parametre": {"entry_rsi": ENTRY, "target_pct": TARGET, "bars": BARS,
                            "cost_pct": COST_PCT},
             "verdict": "ONERI", "live_allowed": False, "sonuclar": {}}
    for sym in ("BTCUSDT", "ETHUSDT"):
        closes = np.asarray([float(x[4]) for x in public_klines.fetch(sym, INTERVAL, total=TOTAL_BARS)])
        blok = len(closes) // k
        sonuc = {"bars": len(closes), "bloklar": []}
        toplam = 0.0
        for b in range(k):
            bas = b * blok
            bit = (b + 1) * blok if b < k - 1 else len(closes)
            # önceki bloktan 21 bar bağlam: RSI ısınsın
            dilim_bas = max(0, bas - 21)
            dilim = closes[dilim_bas:bit]
            tr = rsi2_trades(dilim)
            # PURGE (López de Prado): girişi bu bloğa ait OLMAYAN veya çıkışı
            # sonraki bloğa taşan işlemleri sayma → çift sayım/veri sızıntısı yok.
            kabul = [x for i, x in tr
                     if bas <= dilim_bas + i < bit - BARS]
            net = round(sum(kabul), 3)
            bh = round((float(closes[bit - 1]) / float(closes[bas]) - 1) * 100, 3)
            toplam += net
            sonuc["bloklar"].append({"blok": b + 1, "trades": len(kabul), "net_pct": net,
                                     "bh_pct": bh, "alfa_pct": round(net - bh, 3),
                                     "purge": True})
        pozitif = sum(1 for x in sonuc["bloklar"] if x["net_pct"] > 0)
        alfa_p = sum(1 for x in sonuc["bloklar"] if x["alfa_pct"] > 0)
        sonuc.update({"toplam_net_pct": round(toplam, 3),
                      "pozitif_blok": pozitif, "alfa_pozitif_blok": alfa_p})
        rapor["sonuclar"][sym] = sonuc
        print(sym, "toplam:", round(toplam, 3), "| pozitif blok:", pozitif, "/", k,
              "| alfa pozitif:", alfa_p, "/", k)
        for x in sonuc["bloklar"]:
            print("   ", x)
    out = ROOT / "users" / "strategy_robustness.json"
    out.write_text(json.dumps(rapor, ensure_ascii=False, indent=2), encoding="utf-8")
    print("yazildi:", out)


if __name__ == "__main__":
    main()
