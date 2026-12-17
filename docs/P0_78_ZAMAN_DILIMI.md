# P0-78 Zaman dilimi hipotezi (5.2)

- **Durum (2026-12-17 ölçüm turları):** gerçek veriyle ölçüldü → **doğrulanmadı** (hiçbir aralıkta DSR>=0.95 ve PBO<=0.10 geçilmedi).
  Önceki durum "veri yok" idi. Veri: Binance TR public klines (`api.binance.me`, `scripts/p0_70_trend_dogrulama.py:48,66`)
  ve BIST için borsapy (`scripts/bist_strateji_karsilastirma.py:31-38`). Gerçek borsa verisi; uydurma yok.
  Yerel kopyalar: `users/kline/*_{4h,1h,1d}.csv` (Binance TR, 6 sembol) ve `users/kline/bist/*_{1d,1h}.csv` (BIST, 10 sembol), git dışı.
- **Kural:** veri kaynağındaki mevcut dilimler (gece 00-06, sabah 06-12, öğle 12-18, akşam 18-24 UTC) ayrı ölçülür;
  12 fold, purge 30, embargo 3, maker/taker ayrı, ortalama tutma (mum) raporlanır. Giriş: OOS fold pencerelerindeki her kapanış,
  çıkış: sonraki kapanış (tutma 1 mum), net = getiri − ücret. DSR: `edge_senkron.deflated_sharpe` (N=4 dilim);
  PBO: `edge_senkron.cscv_pbo` (havuz, 6×4=24 veya 10×4=40 konfig × 12 fold).
- **Eşik:** DSR>=0.95 ve PBO<=0.10 geçilmeden "doğrulandı" denmez.
- **Not:** Günlük (1d) mumlarda saat yoktur; Binance 1d damgası 00:00 → tüm işlemler "gece", BIST 1d damgası 09:00 → tümü "sabah"
  dilimine düşer. BIST 1h'de piyasa kapalı olduğu için "gece" diliminde işlem yoktur. Dilim karşılaştırması bu nedenle
  asıl olarak 4h/1h verisinde anlamlıdır.

## Sonuç özeti (HAVUZ, taker 0,15 / maker 0,10 puan)

| veri | aralık | dilim | taker işlem | taker net toplam | taker DSR | taker PBO | maker net toplam | maker DSR | doğrulandı |
|---|---|---|---|---|---|---|---|---|---|
| Binance TR 6 sembol | 4h | gece | 6648 | -672,94 | ~0 | 0,313 | -340,54 | ~0 | hayır |
| Binance TR 6 sembol | 4h | sabah | 3324 | -492,38 | ~0 | 0,313 | -326,18 | ~0 | hayır |
| Binance TR 6 sembol | 4h | öğle | 6648 | -922,82 | ~0 | 0,313 | -590,42 | ~0 | hayır |
| Binance TR 6 sembol | 4h | akşam | 3324 | -597,90 | ~0 | 0,313 | -431,70 | ~0 | hayır |
| Binance TR 6 sembol | 1h | gece | 4974 | -813,33 | 0,000 | 0,496 | -564,63 | 0,000 | hayır |
| Binance TR 6 sembol | 1h | sabah | 4974 | -708,52 | 0,000 | 0,496 | -459,82 | 0,000 | hayır |
| Binance TR 6 sembol | 1h | öğle | 4998 | -887,74 | 0,000 | 0,496 | -637,84 | 0,000 | hayır |
| Binance TR 6 sembol | 1h | akşam | 4998 | -721,39 | 0,000 | 0,496 | -471,49 | 0,000 | hayır |
| Binance TR 6 sembol | 1d | gece | 4752 | -26,14 | 0,127 | 0,714 | +211,46 | 0,373 | hayır |
| Binance TR 6 sembol | 1d | diğer 3 dilim | 0 | veri yok | — | — | veri yok | — | hayır |
| BIST 10 sembol | 1d | sabah | 6000 | -55,25 | 0,093 | 0,472 | +244,75 | 0,556 | hayır |
| BIST 10 sembol | 1d | diğer 3 dilim | 0 | veri yok | — | — | veri yok | — | hayır |
| BIST 10 sembol | 1h | gece | 0 | veri yok | — | — | veri yok | — | hayır |
| BIST 10 sembol | 1h | sabah | 3190 | -350,45 | 0,000 | 0,286 | -190,95 | 0,000 | hayır |
| BIST 10 sembol | 1h | öğle | 6100 | -974,67 | 0,000 | 0,286 | -669,67 | 0,000 | hayır |
| BIST 10 sembol | 1h | akşam | 1030 | +19,09 | 0,347 | 0,286 | +70,59 | 0,932 | hayır |

Havuz PBO (taker=maker, aynı matris): 4h 0,313 · 1h 0,496 · 1d 0,714 · BIST 1d 0,472 · BIST 1h 0,286.
Ortalama tutma tüm dilimlerde 1,0 mum (tanım gereği).

## En iyi tekil sonuçlar (eşiği geçen yok)

- Binance 4h: tüm dilimler negatif; en yüksek tekil DSR 0,240 (SOLTRY gece maker); tekil PBO 0,258–0,698.
- Binance 1h: en yüksek tekil DSR ≈0 (AVAXTRY akşam maker 3,8e-5); tekil PBO 0,425–0,627.
- Binance 1d: BNBTRY gece maker DSR 0,722 / PBO 0,50; taker DSR 0,561 / PBO 0,643; BTCTRY maker 0,373; havuz PBO 0,714 (eşik üstü).
- BIST 1d maker: BIMAS sabah DSR 0,669 / PBO 0,135; GARAN 0,661 / 0,135; ASELS 0,585 / 0,111; THYAO 0,505 / 0,357;
  havuz PBO 0,472. Taker: GARAN 0,500 / 0,294; BIMAS 0,464 / 0,349; ASELS 0,411 / 0,302; THYAO 0,327 / 0,690.
- BIST 1h maker: ASELS akşam DSR 0,996 / kendi PBO 0,004 / 103 işlem / net ort. +0,182 puan — tekil satırda iki eşiği de
  sağlıyor görünüyor. Ancak: (a) 10 sembol × 4 dilim × 2 ücret = 80 denemeden seçilmiş olabilir; deneme sayısı N=40 ile
  DSR 0,897, N=80 ile 0,831 (<0,95), (b) havuz PBO 0,286 > 0,10, (c) veri yalnız ~1 yıl (2025-09-19 → 2026-12-16, 3102 bar).
  Bu yüzden hipotez doğrulanmadı. Diğer BIST 1h maker: BIMAS 0,536 / 0,024; AKBNK 0,529 / 0,060; THYAO 0,353 / 0,321;
  GARAN 0,309 / 0,127; SAHOL 0,302 / 0,008. Taker: ASELS akşam 0,936 / 0,000; AKBNK 0,337 / 0,028; havuz akşam maker DSR 0,932.

- **Betik:** `scripts/p0_78_zaman_dilimi.py` (`--aralik 4h|1h|1d`, `--kaynak binance|bist`; veri yoksa hâlâ "veri yok").
  Test: `tests/test_p0_78_zaman.py` 3 passed.
