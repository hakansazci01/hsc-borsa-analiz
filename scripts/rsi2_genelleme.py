"""RSI(2) kuralı görülmemiş sembollerde de çalışıyor mu? (bilgi denetimi)

Kural BTC/ETH'te seçildi: RSI(2)<10 al, hedef %3 veya 12 bar, %0,5 maliyet.
Bu betik kuralı DEĞİŞTİRMEDEN daha önce hiç kullanmadığımız likit çiftlerde
6 purged blokla ölçer. Amaç: bilgi mi, yoksa BTC/ETH'ye aşırı uyum mu?

Yalnızca ÖNERİ üretir; emir yok.
"""
from __future__ import annotations

import importlib.util
import os
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(r"C:\Users\hakan\OneDrive\Desktop\al sat boto")
sys.path.insert(0, str(ROOT))
from ui import public_klines  # noqa: E402

os.environ.setdefault("HSC_TEST_COST_PCT", "0.50")
spec = importlib.util.spec_from_file_location(
    "rsi2d", ROOT / "scripts" / "rsi2_dayaniklilik.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

SEMBOLLER = ("BTCUSDT", "ETHUSDT",          # kuralın seçildiği (referans)
             "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT")  # görülmemiş
K = 6
BARS = 3000


def main() -> None:
    print(f"maliyet %{mod.COST_PCT} · {BARS} bar 4h · {K} purged blok")
    print(f"{'sembol':10} {'toplam%':>9} {'poz.blok':>9} {'durum':>12}")
    for sym in SEMBOLLER:
        dizi = np.asarray([float(x[4]) for x in
                           public_klines.fetch(sym, "4h", total=BARS)])
        blok = len(dizi) // K
        toplam = 0.0
        poz = 0
        for b in range(K):
            bas = b * blok
            bit = (b + 1) * blok if b < K - 1 else len(dizi)
            dilim = dizi[max(0, bas - 21):bit]
            tr = mod.rsi2_trades(dilim)
            kabul = [x for i, x in tr if bas <= max(0, bas - 21) + i < bit - mod.BARS]
            net = sum(kabul)
            toplam += net
            poz += 1 if net > 0 else 0
        durum = "REFERANS" if sym in ("BTCUSDT", "ETHUSDT") else "GORULMEMIS"
        print(f"{sym:10} {toplam:9.2f} {poz:>6}/{K} {durum:>12}")


if __name__ == "__main__":
    main()
