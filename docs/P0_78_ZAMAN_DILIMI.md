# P0-78 Zaman dilimi hipotezi (5.2)

- **Durum (2026-12-17 ölçüm turu):** gerçek veriyle ölçüldü → **doğrulanmadı**. Önceki durum "veri yok" idi;
  veri: Binance TR public klines (`api.binance.me`, 4h, 6 sembol: BTCTRY, ETHTRY, BNBTRY, SOLTRY, XRPTRY,
  AVAXTRY; her biri 10.000 bar, 2022-05-25 → 2026-12-17; `users/kline/*_4h.csv`, git dışı). Uydurma veri yok.
- **Kural:** veri kaynağındaki mevcut dilimler (gece 00-06, sabah 06-12, öğle 12-18, akşam 18-24 UTC) ayrı
  ölçülür; 12 fold, purge 30, embargo 3, maker/taker ayrı, ortalama tutma (mum) raporlanır. Giriş: OOS fold
  pencerelerindeki her 4h kapanış, çıkış: sonraki kapanış (tutma 1 mum), net = getiri − ücret.
- **Eşik:** DSR>=0.95 ve PBO<=0.10 (PBO havuz, 24 konfig × 12 fold) geçilmeden "doğrulandı" denmez.
  DSR: `edge_senkron.deflated_sharpe` (N=4 dilim), PBO: `edge_senkron.cscv_pbo`.
- **Sonuç (havuz, taker 0,15 puan):**

| dilim | işlem | net toplam (puan) | ort. tutma (mum) | DSR | PBO | doğrulandı |
|---|---|---|---|---|---|---|
| gece | 6648 | -672,94 | 1,0 | ~0,000 | 0,313 | hayır |
| sabah | 3324 | -492,38 | 1,0 | ~0,000 | 0,313 | hayır |
| öğle | 6648 | -922,82 | 1,0 | ~0,000 | 0,313 | hayır |
| akşam | 3324 | -597,90 | 1,0 | ~0,000 | 0,313 | hayır |

  Maker (0,10 puan) havuzda da tüm dilimler negatif ve DSR<0,95. En yüksek tekil DSR: SOLTRY gece maker 0,240
  (eşik 0,95 altında). Tekil sembol PBO aralığı 0,258–0,698 (hepsi >0,10).
- **Betik:** `scripts/p0_78_zaman_dilimi.py` (`gercek_olcum()`; veri yoksa hâlâ "veri yok").
  Test: `tests/test_p0_78_zaman.py` 3 passed.
