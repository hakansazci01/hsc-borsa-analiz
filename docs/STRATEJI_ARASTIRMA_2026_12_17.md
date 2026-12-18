# Otonom Strateji Araştırma Turu 1 — Gerçek Veri Ölçümü (2026-12-17/18)

- **Amaç:** 5.1/5.2 sonrası, mevcut gerçek veride eşiği (DSR>=0.95 ve PBO<=0.10) geçen doğrulanabilir bir kural aramak. Yeni özellik eklenmedi; canlı emir yok.

- **Veri:** Yalnız yerel gerçek CSV'ler: Binance TR public klines (`users/kline/*_{4h,1h,1d}.csv`) ve BIST borsapy/TradingView (`users/kline/bist/*_{4h,1h,1d}_max.csv`). Uydurma/sanal veri yok.

- **Yöntem:** Önceden tanımlı 84 aday-veri kümesi kombinasyonu × 2 ücret (maker 0,10 / taker 0,15 puan) + 13 saat komşusu × 2 ücret = **N=194 deneme**. 12 fold walk-forward (`walk_forward_folds`, purge 30, embargo 3); parametre her foldda yalnız eğitimde seçilir, OOS'ta ölçülür. DSR `ui/edge_senkron.deflated_sharpe` (N=194), PBO `ui/edge_senkron.cscv_pbo` (fold matrisi, 12 blok). Eşikler değişmedi. Ölçüm betiği: `scripts/strateji_arastirma_2026_12_17.py`; ham çıktı: `results/strateji_arastirma_2026_12_17.json`.


## 1. Veri kümeleri

| Veri | Aralık | Sembol | Bar/sembol | Başlangıç | Bitiş |
|---|---|---|---|---|---|
| Binance_TR_4h | 4h | 6 | 10000 | 2022-05-25 | 2026-12-17 |
| Binance_TR_1h | 1h | 6 | 10000 | 2025-10-26 | 2026-12-17 |
| Binance_TR_1d | 1d | 6 | 2555 | 2019-12-20 | 2026-12-17 |
| BIST_4h | 4h | 10 | 5199 | 2020-01-02 | 2026-12-17 |
| BIST_1d | 1d | 10 | 3650 | 2012-05-29 | 2026-12-17 |
| BIST_1h | 1h | 10 | 7378 | 2024-01-02 | 2026-12-17 |

- BIST için bu turda `borsapy` `period='max'` ile daha uzun geçmiş çekildi: 1h **7378 bar** (2024-01-02 → 2026-12-17; önceki 3102 bar / 1 yıl), 1d **3650 bar** (2012-05-29 → 2026-12-17; önceki 1825 bar / 5 yıl), 4h **5199 bar** (2020-01-02 → 2026-12-17; günde 3 bar: 09:00, 13:00, 17:00).

- **Daha uzun 1h BIST geçmişi (borsapy dışı) araştırması:** `yfinance` ile ASELS.IS 1h: `period='730d'` → 6365 bar (2024-01-18 → 2026-12-17), `period='max'` → 4412 bar (2024-12-18'den). Yani Yahoo da 1h'de ~2 yıldan geriye gitmiyor (`.venv/Lib/site-packages/yfinance/scrapers/history.py:242,3043` — 730 gün sınırı). borsapy TradingView sağlayıcısı `PERIOD_DAYS['max']=3650` istese de (`borsapy/_providers/tradingview.py:119-131,370-400`) TradingView 1h geçmişini 2024-01-02'de kesiyor. Bu nedenle 1h BIST için 2024-01-02 öncesi gerçek veri **veri yok**; 2 yıl (7378 bar) en uzun doğrulanabilir geçmiş.

- 4h BIST bar yapısı doğrulandı: 09:00 barı 09:00-13:00 (kapanışı 1h 12:00 kapanışıyla aynı), 17:00 barı 17:00-18:00 kapanış seansı (kapanışı 1h 18:00 kapanışıyla aynı). Yani 17:00 kapanışı = günlük kapanış (18:00); sonraki 09:00 barı kapanışı = ertesi gün 13:00.


## 2. ASELS 1h akşam maker satırı — derin inceleme

- **Önceki bulgu (1 yıl, 3102 bar):** ASELS 1h maker akşam tek satır DSR 0,996 / PBO 0,004; N=80 ile DSR 0,831; havuz PBO 0,286 → doğrulanmadı.

- **Yeni uzun veri (7378 bar, 2024-01-02 → 2026-12-17):** ASELS 1h %70 IS / son %30 OOS, saat 18 (kapanış) → sonraki bar 09:00 (açılış) maker: işlem 212, net ort. 0,1984, toplam 42,07, t=4,55, DSR(N=194)=0,9747.

- **ASELS 1h 10 saat komşusu (tam örneklem, maker 0,10, burn-in 250):**

| Saat | İşlem | Net ort. (puan) | Toplam | t | DSR (N=194) |
|---|---|---|---|---|---|
| 9:00 | 7165 | -0,0812 | -581,79 | -6,07 | 0,0000 |
| 10:00 | 7165 | -0,0738 | -528,46 | -8,48 | 0,0000 |
| 11:00 | 7165 | -0,1069 | -766,03 | -16,62 | 0,0000 |
| 12:00 | 7165 | -0,1216 | -871,09 | -20,41 | 0,0000 |
| 13:00 | 7095 | -0,0989 | -702,01 | -14,10 | 0,0000 |
| 14:00 | 7094 | -0,1216 | -862,71 | -16,19 | 0,0000 |
| 15:00 | 7095 | -0,1203 | -853,63 | -15,51 | 0,0000 |
| 16:00 | 7095 | -0,1643 | -1.165,74 | -18,52 | 0,0000 |
| 17:00 | 7095 | -0,1046 | -741,91 | -34,74 | 0,0000 |
| 18:00 | 7085 | 0,0815 | 577,36 | 7,17 | 1,0000 |

- Yalnız 18:00 dilimi pozitif; 09:00–17:00 dilimlerinin tamamı negatif. Sinyal bir saat platosu değil, kapanış seansına özgü.

- **Aynı fikir diğer BIST sembolleri (1h saat 18, maker, tam örneklem):** THYAO 0,1010, GARAN 0,1023, AKBNK 0,1310, ASELS 0,1333, SISE 0,0033, EREGL 0,0668, TUPRS 0,0327, KCHOL 0,0718, SAHOL 0,0577, BIMAS 0,1148. 10 sembolün tamamı pozitif; havuz 7085 işlem ort. 0,0815, t=7,17.

- **Burn-in / OOS / komşu kararlılığı (ASELS 1h):**

| Test | İşlem | Net ort. | Toplam | t | DSR (N=194) | PBO | Sonuç |
|---|---|---|---|---|---|---|---|
| ASELS %70 IS / son %30 OOS, sabit saat 18 maker | 212 | 0,1984 | 42,07 | 4,55 | 0,9747 | - | DSR<0,95 |
| ASELS 12 fold, 10 saat arasından eğitimde seç, maker | 244 | 0,0215 | 5,25 | - | 0,0059 | 0,0159 | geçmedi |
| BIST 1h havuz 10 sembol, 12 fold 10 saat seçimi, maker | 2441 | 0,0521 | 127,08 | - | 0,3430 | 0,0000 | geçmedi |
| BIST 1h havuz, sabit saat 18, 12 fold OOS, maker | 2442 | 0,0709 | 173,24 | 3,15 | 0,6456 (yerel N=10: 0,9341) | - | DSR<0,95 |
| BIST 1h havuz, sabit saat 18, 12 fold OOS, taker | 2442 | 0,0209 | 51,14 | 0,93 | 0,0353 | - | DSR<0,95 |

- ASELS 12 fold seçimleri: H18, H9, H17, H10, H9, H9, H18, H18, H9, H9, H9, H18 → eğitimde saat seçimi oynak; OOS ort. +0,0215'e düşüyor. BIST havuz 12 fold seçimleri: H18, H18, H18, H10, H18, H18, H18, H18, H18, H18, H18, H10.

- **Sonuç (ASELS 1h akşam):** Tek sembol/1h satırı global çoklu test (N=194) ve 12 fold OOS'ta DSR>=0,95 şartını geçmiyor; havuzda bile 12 fold seçimli DSR 0,343. Doğrulanmadı.


## 3. Sistematik aday taraması (önceden tanımlı 4 aile)

- **F1 Kırılım (Donchian):** kapanış önceki L barın en yükseğini aşarsa giriş; H bar sonra kapanışta çıkış. L∈{20,55}, H∈{5,10} → 4 aday.

- **F2 Trend takibi:** SMA kısa/uzun yukarı kesişim + ATR izleyen stop (`p0_69.trend_sinyalleri` / `simule_trend`). MA∈{(20,100),(50,200)}, ATR çarpanı∈{2,0; 3,0} → 4 aday.

- **F3 Volatilite rejimi + momentum:** M bar momentum pozitif ve ATR% eğitim medyanının altında/üstünde. M∈{5,20}, rejim∈{düşük, yüksek} → 4 aday.

- **F4 Zaman dilimi:** gece/sabah/öğle/akşam dilimlerinde kapanış→sonraki kapanış (1h ve Binance 4h; BIST 4h'de bar saatleri 09/13/17 olduğu için F4 ana taramaya girmedi, ayrı derin incelemede 3 bar saati olarak test edildi) → 4 aday.

- Toplam: Binance 4h/1h 16'şar, Binance 1d 12, BIST 4h 12, BIST 1d 12, BIST 1h 16 = **84 aday-küme × 2 ücret = 168**; ayrıca BIST 1h 10 saat + BIST 4h 3 saat komşusu × 2 ücret = 26 → **N=194**.


### 3.1 Fold içi seçim sonucu (havuz, her foldda eğitimde en iyi aday seçilir)

| Veri | Ücret | İşlem | Net ort. | Net toplam | DSR (N=194) | PBO | Sonuç |
|---|---|---|---|---|---|---|---|
| Binance_TR_4h | maker | 1769 | 0,1448 | 256,23 | 0,3571 | 0,9325 | geçmedi |
| Binance_TR_4h | taker | 1769 | 0,0948 | 167,78 | 0,1095 | 0,9325 | geçmedi |
| Binance_TR_1h | maker | 2055 | -0,1659 | -340,89 | 0,0000 | 0,2817 | geçmedi |
| Binance_TR_1h | taker | 2055 | -0,2159 | -443,64 | 0,0000 | 0,2817 | geçmedi |
| Binance_TR_1d | maker | 338 | 4,5621 | 1.542,00 | 0,9809 | 0,7381 | geçmedi |
| Binance_TR_1d | taker | 338 | 4,5121 | 1.525,10 | 0,9770 | 0,7381 | geçmedi |
| BIST_4h | maker | 480 | 0,3479 | 166,98 | 0,0842 | 0,2024 | geçmedi |
| BIST_4h | taker | 480 | 0,2979 | 142,98 | 0,0574 | 0,2024 | geçmedi |
| BIST_1d | maker | 636 | -0,4711 | -299,61 | 0,0000 | 0,3016 | geçmedi |
| BIST_1d | taker | 636 | -0,5211 | -331,41 | 0,0000 | 0,2937 | geçmedi |
| BIST_1h | maker | 680 | 0,0315 | 21,40 | 0,0079 | 0,6151 | geçmedi |
| BIST_1h | taker | 680 | -0,0185 | -12,60 | 0,0016 | 0,6310 | geçmedi |

- Binance 1d fold seçimli sonuç DSR'yi geçti (0,981) ama PBO 0,738 > 0,10 → geçmedi. BIST 4h ana taramada F1/F2/F3 karışık seçim yüzünden DSR 0,084 / PBO 0,202; zaman dilimi ailesi ayrı ölçüldüğünde (aşağıda) eşiği geçen aday çıktı. Diğer tüm veri kümeleri eşiği geçmedi.


### 3.2 Aday bazında sonuçlar (maker 0,10 puan, 12 fold OOS pencereleri; DSR N=194)

Not: PBO aile içi CSCV değeridir; taker 0,15 için tüm adayların sayıları `results/strateji_arastirma_2026_12_17.json` içinde `tarama.*.taker.adaylar` altındadır.


**Binance_TR_4h** (fold seçimleri: F2_trend_MA20_100_ATR2.0, F2_trend_MA50_200_ATR3.0, F1_kirilim_L55_H10, F2_trend_MA50_200_ATR2.0, F2_trend_MA50_200_ATR3.0, F1_kirilim_L20_H10, F2_trend_MA50_200_ATR3.0, F4_dilim_gece, F2_trend_MA50_200_ATR3.0, F4_dilim_aksam, F4_dilim_ogle, F2_trend_MA20_100_ATR3.0)

| Aday | Parametre | İşlem | Net ort. | Toplam | t | DSR (N=194) | PBO (aile) | Sonuç |
|---|---|---|---|---|---|---|---|---|
| F2_trend_MA50_200_ATR3.0 | trend_MA50_200_ATR3.0 | 48 | 1,8463 | 88,62 | 0,68 | 0,0022 | 0,9087 | geçmedi |
| F2_trend_MA20_100_ATR3.0 | trend_MA20_100_ATR3.0 | 101 | 1,8319 | 185,03 | 1,22 | 0,0150 | 0,9087 | geçmedi |
| F1_kirilim_L55_H10 | kirilim_L55_H10 | 1352 | 0,9477 | 1.281,36 | 5,96 | 0,9997 | 0,8492 | geçmedi |
| F1_kirilim_L55_H5 | kirilim_L55_H5 | 1362 | 0,5275 | 718,42 | 4,44 | 0,9652 | 0,8492 | geçmedi |
| F1_kirilim_L20_H10 | kirilim_L20_H10 | 2130 | 0,4596 | 978,97 | 3,81 | 0,8652 | 0,8492 | geçmedi |
| F1_kirilim_L20_H5 | kirilim_L20_H5 | 2142 | 0,2446 | 523,95 | 2,77 | 0,5074 | 0,8492 | geçmedi |
| F2_trend_MA20_100_ATR2.0 | trend_MA20_100_ATR2.0 | 102 | 0,2197 | 22,41 | 0,35 | 0,0062 | 0,9087 | geçmedi |
| F3_vol_mom_M5_yuksek | vol_mom_M5_yuksek | 5920 | -0,0467 | -276,62 | -2,00 | 0,0000 | 0,7500 | geçmedi |
| F3_vol_mom_M20_yuksek | vol_mom_M20_yuksek | 5913 | -0,0506 | -299,02 | -2,15 | 0,0000 | 0,7500 | geçmedi |
| F4_dilim_gece | dilim_gece | 6624 | -0,0514 | -340,65 | -3,04 | 0,0000 | 0,3333 | geçmedi |
| F3_vol_mom_M5_dusuk | vol_mom_M5_dusuk | 4121 | -0,0772 | -318,32 | -3,86 | 0,0000 | 0,7500 | geçmedi |
| F4_dilim_ogle | dilim_ogle | 6624 | -0,0885 | -586,34 | -4,10 | 0,0000 | 0,3333 | geçmedi |
| F4_dilim_sabah | dilim_sabah | 3312 | -0,0983 | -325,57 | -2,91 | 0,0000 | 0,3333 | geçmedi |
| F3_vol_mom_M20_dusuk | vol_mom_M20_dusuk | 4190 | -0,1076 | -450,95 | -5,32 | 0,0000 | 0,7500 | geçmedi |
| F4_dilim_aksam | dilim_aksam | 3312 | -0,1276 | -422,47 | -5,01 | 0,0000 | 0,3333 | geçmedi |
| F2_trend_MA50_200_ATR2.0 | trend_MA50_200_ATR2.0 | 50 | -0,8422 | -42,11 | -1,59 | 0,0001 | 0,9087 | geçmedi |

**Binance_TR_1h** (fold seçimleri: F1_kirilim_L55_H10, F4_dilim_gece, F2_trend_MA50_200_ATR2.0, F1_kirilim_L55_H5, F4_dilim_aksam, F2_trend_MA50_200_ATR2.0, F1_kirilim_L20_H10, F2_trend_MA50_200_ATR2.0, F2_trend_MA50_200_ATR3.0, F2_trend_MA20_100_ATR3.0, F4_dilim_gece, F4_dilim_gece)

| Aday | Parametre | İşlem | Net ort. | Toplam | t | DSR (N=194) | PBO (aile) | Sonuç |
|---|---|---|---|---|---|---|---|---|
| F4_dilim_sabah | dilim_sabah | 4962 | -0,0906 | -449,72 | -11,13 | 0,0000 | 0,6111 | geçmedi |
| F4_dilim_aksam | dilim_aksam | 4974 | -0,0948 | -471,51 | -10,85 | 0,0000 | 0,6111 | geçmedi |
| F3_vol_mom_M20_yuksek | vol_mom_M20_yuksek | 4715 | -0,1048 | -494,06 | -10,41 | 0,0000 | 0,8254 | geçmedi |
| F3_vol_mom_M5_dusuk | vol_mom_M5_dusuk | 5002 | -0,1056 | -528,16 | -15,05 | 0,0000 | 0,8254 | geçmedi |
| F4_dilim_gece | dilim_gece | 4950 | -0,1124 | -556,46 | -13,90 | 0,0000 | 0,6111 | geçmedi |
| F3_vol_mom_M20_dusuk | vol_mom_M20_dusuk | 5210 | -0,1138 | -593,06 | -15,83 | 0,0000 | 0,8254 | geçmedi |
| F3_vol_mom_M5_yuksek | vol_mom_M5_yuksek | 4774 | -0,1180 | -563,37 | -11,32 | 0,0000 | 0,8254 | geçmedi |
| F1_kirilim_L20_H5 | kirilim_L20_H5 | 2023 | -0,1238 | -250,48 | -3,85 | 0,0000 | 0,0238 | geçmedi |
| F4_dilim_ogle | dilim_ogle | 4986 | -0,1277 | -636,92 | -11,02 | 0,0000 | 0,6111 | geçmedi |
| F1_kirilim_L20_H10 | kirilim_L20_H10 | 1985 | -0,2439 | -484,07 | -5,99 | 0,0000 | 0,0238 | geçmedi |
| F1_kirilim_L55_H5 | kirilim_L55_H5 | 1028 | -0,2901 | -298,25 | -6,62 | 0,0000 | 0,0238 | geçmedi |
| F2_trend_MA20_100_ATR2.0 | trend_MA20_100_ATR2.0 | 122 | -0,4488 | -54,76 | -3,14 | 0,0000 | 0,2738 | geçmedi |
| F1_kirilim_L55_H10 | kirilim_L55_H10 | 1002 | -0,4961 | -497,10 | -9,02 | 0,0000 | 0,0238 | geçmedi |
| F2_trend_MA50_200_ATR2.0 | trend_MA50_200_ATR2.0 | 52 | -0,5365 | -27,90 | -2,22 | 0,0001 | 0,2738 | geçmedi |
| F2_trend_MA20_100_ATR3.0 | trend_MA20_100_ATR3.0 | 119 | -0,7520 | -89,49 | -4,40 | 0,0000 | 0,2738 | geçmedi |
| F2_trend_MA50_200_ATR3.0 | trend_MA50_200_ATR3.0 | 51 | -0,9981 | -50,91 | -3,24 | 0,0000 | 0,2738 | geçmedi |

**Binance_TR_1d** (fold seçimleri: F1_kirilim_L20_H10, F2_trend_MA20_100_ATR2.0, F1_kirilim_L55_H10, F1_kirilim_L55_H5, F1_kirilim_L55_H10, F1_kirilim_L55_H10, F3_vol_mom_M20_dusuk, F2_trend_MA50_200_ATR3.0, F2_trend_MA20_100_ATR2.0, F1_kirilim_L20_H10, F2_trend_MA50_200_ATR3.0, F2_trend_MA20_100_ATR3.0)

| Aday | Parametre | İşlem | Net ort. | Toplam | t | DSR (N=194) | PBO (aile) | Sonuç |
|---|---|---|---|---|---|---|---|---|
| F1_kirilim_L20_H10 | kirilim_L20_H10 | 537 | 6,3375 | 3.403,22 | 7,00 | 1,0000 | 0,1230 | geçmedi |
| F1_kirilim_L55_H10 | kirilim_L55_H10 | 376 | 5,9657 | 2.243,10 | 5,09 | 0,9998 | 0,1230 | geçmedi |
| F2_trend_MA20_100_ATR2.0 | trend_MA20_100_ATR2.0 | 34 | 3,8676 | 131,50 | 0,69 | 0,0015 | 0,8730 | geçmedi |
| F2_trend_MA50_200_ATR2.0 | trend_MA50_200_ATR2.0 | 12 | 3,5331 | 42,40 | 0,72 | 0,0080 | 0,8730 | geçmedi |
| F1_kirilim_L55_H5 | kirilim_L55_H5 | 416 | 3,3474 | 1.392,50 | 5,79 | 0,9999 | 0,1230 | geçmedi |
| F1_kirilim_L20_H5 | kirilim_L20_H5 | 594 | 3,3371 | 1.982,22 | 7,03 | 1,0000 | 0,1230 | geçmedi |
| F2_trend_MA20_100_ATR3.0 | trend_MA20_100_ATR3.0 | 33 | 3,2170 | 106,16 | 0,58 | 0,0022 | 0,8730 | geçmedi |
| F2_trend_MA50_200_ATR3.0 | trend_MA50_200_ATR3.0 | 12 | 1,1760 | 14,11 | 0,29 | 0,0047 | 0,8730 | geçmedi |
| F3_vol_mom_M20_yuksek | vol_mom_M20_yuksek | 1015 | 0,5581 | 566,44 | 3,69 | 0,8431 | 0,8254 | geçmedi |
| F3_vol_mom_M5_yuksek | vol_mom_M5_yuksek | 851 | 0,5266 | 448,11 | 3,24 | 0,6950 | 0,8254 | geçmedi |
| F3_vol_mom_M5_dusuk | vol_mom_M5_dusuk | 1305 | 0,3717 | 485,08 | 2,97 | 0,5960 | 0,8254 | geçmedi |
| F3_vol_mom_M20_dusuk | vol_mom_M20_dusuk | 1508 | 0,3553 | 535,85 | 3,19 | 0,6909 | 0,8254 | geçmedi |

**BIST_4h** (fold seçimleri: F1_kirilim_L55_H5, F2_trend_MA20_100_ATR3.0, F2_trend_MA20_100_ATR3.0, F2_trend_MA50_200_ATR3.0, F2_trend_MA50_200_ATR3.0, F1_kirilim_L55_H10, F1_kirilim_L20_H10, F2_trend_MA50_200_ATR3.0, F2_trend_MA20_100_ATR3.0, F2_trend_MA50_200_ATR2.0, F2_trend_MA50_200_ATR3.0, F2_trend_MA20_100_ATR2.0)

| Aday | Parametre | İşlem | Net ort. | Toplam | t | DSR (N=194) | PBO (aile) | Sonuç |
|---|---|---|---|---|---|---|---|---|
| F2_trend_MA20_100_ATR3.0 | trend_MA20_100_ATR3.0 | 102 | 2,9833 | 304,29 | 3,12 | 0,6802 | 0,7460 | geçmedi |
| F2_trend_MA20_100_ATR2.0 | trend_MA20_100_ATR2.0 | 102 | 2,4142 | 246,25 | 3,07 | 0,6622 | 0,7460 | geçmedi |
| F2_trend_MA50_200_ATR3.0 | trend_MA50_200_ATR3.0 | 44 | 1,3992 | 61,57 | 1,28 | 0,0448 | 0,7460 | geçmedi |
| F2_trend_MA50_200_ATR2.0 | trend_MA50_200_ATR2.0 | 44 | 1,1112 | 48,89 | 1,27 | 0,0346 | 0,7460 | geçmedi |
| F1_kirilim_L20_H10 | kirilim_L20_H10 | 2142 | 0,8752 | 1.874,62 | 8,77 | 1,0000 | 0,1667 | geçmedi |
| F1_kirilim_L55_H10 | kirilim_L55_H10 | 1423 | 0,7524 | 1.070,67 | 6,07 | 0,9995 | 0,1667 | geçmedi |
| F1_kirilim_L55_H5 | kirilim_L55_H5 | 1472 | 0,4239 | 623,93 | 4,89 | 0,9839 | 0,1667 | geçmedi |
| F1_kirilim_L20_H5 | kirilim_L20_H5 | 2200 | 0,3957 | 870,45 | 5,75 | 0,9987 | 0,1667 | geçmedi |
| F3_vol_mom_M20_dusuk | vol_mom_M20_dusuk | 5296 | -0,0129 | -68,48 | -0,78 | 0,0002 | 0,8611 | geçmedi |
| F3_vol_mom_M20_yuksek | vol_mom_M20_yuksek | 4026 | -0,0146 | -58,76 | -0,59 | 0,0004 | 0,8611 | geçmedi |
| F3_vol_mom_M5_dusuk | vol_mom_M5_dusuk | 4994 | -0,0186 | -93,08 | -1,08 | 0,0001 | 0,8611 | geçmedi |
| F3_vol_mom_M5_yuksek | vol_mom_M5_yuksek | 3688 | -0,0208 | -76,74 | -0,83 | 0,0002 | 0,8611 | geçmedi |

**BIST_1d** (fold seçimleri: F2_trend_MA20_100_ATR3.0, F1_kirilim_L20_H10, F3_vol_mom_M5_yuksek, F2_trend_MA20_100_ATR2.0, F1_kirilim_L20_H10, F1_kirilim_L20_H10, F2_trend_MA20_100_ATR3.0, F2_trend_MA50_200_ATR2.0, F2_trend_MA20_100_ATR3.0, F2_trend_MA20_100_ATR3.0, F1_kirilim_L55_H5, F2_trend_MA20_100_ATR3.0)

| Aday | Parametre | İşlem | Net ort. | Toplam | t | DSR (N=194) | PBO (aile) | Sonuç |
|---|---|---|---|---|---|---|---|---|
| F2_trend_MA20_100_ATR3.0 | trend_MA20_100_ATR3.0 | 63 | 4,2854 | 269,98 | 1,92 | 0,1145 | 0,2024 | geçmedi |
| F2_trend_MA20_100_ATR2.0 | trend_MA20_100_ATR2.0 | 63 | 3,1668 | 199,51 | 1,70 | 0,0438 | 0,2024 | geçmedi |
| F2_trend_MA50_200_ATR3.0 | trend_MA50_200_ATR3.0 | 34 | 1,8953 | 64,44 | 0,99 | 0,0235 | 0,2024 | geçmedi |
| F2_trend_MA50_200_ATR2.0 | trend_MA50_200_ATR2.0 | 34 | 1,4108 | 47,97 | 0,79 | 0,0081 | 0,2024 | geçmedi |
| F1_kirilim_L20_H10 | kirilim_L20_H10 | 1479 | 0,9611 | 1.421,48 | 4,46 | 0,9579 | 0,8571 | geçmedi |
| F1_kirilim_L55_H10 | kirilim_L55_H10 | 1058 | 0,8608 | 910,69 | 3,15 | 0,6530 | 0,8571 | geçmedi |
| F1_kirilim_L55_H5 | kirilim_L55_H5 | 1117 | 0,4973 | 555,44 | 2,62 | 0,4444 | 0,8571 | geçmedi |
| F1_kirilim_L20_H5 | kirilim_L20_H5 | 1569 | 0,4311 | 676,33 | 2,94 | 0,5713 | 0,8571 | geçmedi |
| F3_vol_mom_M5_dusuk | vol_mom_M5_dusuk | 3347 | 0,0484 | 162,09 | 1,42 | 0,0902 | 0,3294 | geçmedi |
| F3_vol_mom_M20_dusuk | vol_mom_M20_dusuk | 3469 | 0,0089 | 31,05 | 0,27 | 0,0064 | 0,3294 | geçmedi |
| F3_vol_mom_M5_yuksek | vol_mom_M5_yuksek | 2923 | 0,0082 | 24,02 | 0,17 | 0,0049 | 0,3294 | geçmedi |
| F3_vol_mom_M20_yuksek | vol_mom_M20_yuksek | 3062 | 0,0009 | 2,86 | 0,02 | 0,0031 | 0,3294 | geçmedi |

**BIST_1h** (fold seçimleri: F1_kirilim_L20_H10, F2_trend_MA50_200_ATR3.0, F2_trend_MA50_200_ATR2.0, F2_trend_MA50_200_ATR2.0, F4_dilim_aksam, F2_trend_MA20_100_ATR3.0, F2_trend_MA50_200_ATR3.0, F2_trend_MA20_100_ATR2.0, F2_trend_MA20_100_ATR3.0, F2_trend_MA50_200_ATR3.0, F1_kirilim_L55_H10, F1_kirilim_L55_H10)

| Aday | Parametre | İşlem | Net ort. | Toplam | t | DSR (N=194) | PBO (aile) | Sonuç |
|---|---|---|---|---|---|---|---|---|
| F2_trend_MA50_200_ATR2.0 | trend_MA50_200_ATR2.0 | 85 | 0,4370 | 37,15 | 1,22 | 0,0293 | 0,9167 | geçmedi |
| F2_trend_MA50_200_ATR3.0 | trend_MA50_200_ATR3.0 | 84 | 0,2783 | 23,38 | 0,68 | 0,0120 | 0,9167 | geçmedi |
| F2_trend_MA20_100_ATR3.0 | trend_MA20_100_ATR3.0 | 141 | 0,2127 | 29,99 | 0,80 | 0,0206 | 0,9167 | geçmedi |
| F2_trend_MA20_100_ATR2.0 | trend_MA20_100_ATR2.0 | 144 | 0,1829 | 26,34 | 0,80 | 0,0199 | 0,9167 | geçmedi |
| F1_kirilim_L55_H10 | kirilim_L55_H10 | 1660 | 0,0905 | 150,15 | 1,50 | 0,1047 | 0,4881 | geçmedi |
| F4_dilim_aksam | dilim_aksam | 2442 | 0,0709 | 173,24 | 3,15 | 0,6456 | 0,0000 | geçmedi |
| F1_kirilim_L20_H10 | kirilim_L20_H10 | 2476 | 0,0655 | 162,16 | 1,33 | 0,0773 | 0,4881 | geçmedi |
| F1_kirilim_L55_H5 | kirilim_L55_H5 | 1677 | -0,0175 | -29,27 | -0,44 | 0,0007 | 0,4881 | geçmedi |
| F1_kirilim_L20_H5 | kirilim_L20_H5 | 2520 | -0,0194 | -48,98 | -0,59 | 0,0004 | 0,4881 | geçmedi |
| F3_vol_mom_M5_yuksek | vol_mom_M5_yuksek | 5866 | -0,0726 | -425,98 | -6,89 | 0,0000 | 0,5952 | geçmedi |
| F3_vol_mom_M20_dusuk | vol_mom_M20_dusuk | 5746 | -0,0778 | -446,84 | -8,90 | 0,0000 | 0,5952 | geçmedi |
| F4_dilim_sabah | dilim_sabah | 7323 | -0,0868 | -635,64 | -8,38 | 0,0000 | 0,0000 | geçmedi |
| F3_vol_mom_M20_yuksek | vol_mom_M20_yuksek | 5905 | -0,0962 | -568,29 | -8,84 | 0,0000 | 0,5952 | geçmedi |
| F3_vol_mom_M5_dusuk | vol_mom_M5_dusuk | 5559 | -0,1013 | -563,15 | -11,22 | 0,0000 | 0,5952 | geçmedi |
| F4_dilim_ogle | dilim_ogle | 14595 | -0,1375 | -2.006,76 | -27,19 | 0,0000 | 0,0000 | geçmedi |
| F4_dilim_gece | dilim_gece | 0 | - | 0,00 | - | - | 0,0000 | geçmedi |

- Tek aday satırında DSR'yi geçenler (F1 kırılım) PBO aile/ortak matriste 0,123–0,857 ile eşiğin üstünde kaldı; hiçbiri iki şartı birlikte sağlamadı.


## 4. Eşiği geçen aday: BIST 4h kapanış (17:00) → ertesi gün 13:00 (09:00 barı kapanışı)

- **Kural:** BIST 10 sembol (THYAO, GARAN, AKBNK, ASELS, SISE, EREGL, TUPRS, KCHOL, SAHOL, BIMAS). Günün kapanış barı 17:00 kapanışında (günlük kapanış 18:00) al; ertesi gün 09:00 4h barının kapanışında (13:00) sat. Tek pozisyon, aynı gün kapanıştan önce yeniden giriş yok (bar başına bir işlem).

- **Neden 'aynı fikrin 4h karşılığı':** 1h saat 18 kapanış→ertesi açılış (09:00) getirisi t=7,17 iken 4h 17:00 kapanış→ertesi 13:00 kapanış getirisi daha güçlü; yani gece + sabah getirisi. Bu, ASELS 1h akşam satırının daha uzun 4h geçmişindeki karşılığıdır.


**12 fold walk-forward seçim (BIST 4h, bar saatleri 09/13/17 arasından eğitimde seç):**

| Ücret | Fold seçimleri | İşlem | Net ort. | Net toplam | DSR (N=194) | PBO | Sonuç |
|---|---|---|---|---|---|---|---|
| maker | H17, H17, H17, H17, H17, H17, H17, H17, H17, H17, H17, H17 | 5690 | 0,1860 | 1.058,48 | 1,0000 | 0,0000 | geçti |
| taker | H17, H17, H17, H17, H17, H17, H17, H17, H17, H17, H17, H17 | 5690 | 0,1360 | 773,98 | 0,9990 | 0,0000 | geçti |

- 12 foldun **tamamında** eğitimde 17:00 barı seçildi (H17); PBO 0,000. Maker DSR≈1,000, taker DSR 0,99895 → **DSR>=0.95 ve PBO<=0.10 birlikte geçti (havuz, 10 sembol).**


**Tam örneklem (burn-in 250 sonrası, saat 17:00→sonraki bar kapanışı):**

| Ücret | İşlem | Net ort. | Toplam | Std | t | DSR (N=194) |
|---|---|---|---|---|---|---|
| maker | 16425 | 0,2129 | 3.497,48 | 1,7899 | 15,25 | 1,000000 |
| taker | 16425 | 0,1629 | 2.676,23 | 1,7899 | 11,67 | 1,000000 |

**Yıl bazı (maker 0,10; burn-in sonrası):**

| Yıl | İşlem | Net ort. | Toplam | t |
|---|---|---|---|---|
| 2020 | 1670 | 0,2071 | 345,86 | 5,99 |
| 2021 | 2460 | 0,1792 | 440,90 | 5,22 |
| 2022 | 2500 | 0,4702 | 1.175,45 | 12,04 |
| 2023 | 2460 | 0,2326 | 572,31 | 5,67 |
| 2024 | 2480 | 0,2326 | 576,72 | 7,36 |
| 2025 | 2485 | 0,0951 | 236,43 | 2,65 |
| 2026 | 2370 | 0,0632 | 149,81 | 1,67 |

- 2020–2026 tüm yıllar pozitif; ancak ortalama 2025 (+0,095) ve 2026 (+0,063) ile zayıflıyor (2026 t=1,67).


**Sembol bazı (maker 0,10):**

| Sembol | Tam örneklem işlem | Tam ort. | Tam t | 12 fold OOS işlem | OOS ort. | OOS t |
|---|---|---|---|---|---|---|
| THYAO | 1643 | 0,2828 | 6,79 | 569 | 0,2744 | 4,05 |
| GARAN | 1643 | 0,2565 | 5,23 | 569 | 0,1401 | 1,69 |
| AKBNK | 1642 | 0,1995 | 4,03 | 569 | 0,1145 | 1,33 |
| ASELS | 1643 | 0,3481 | 7,52 | 569 | 0,3604 | 4,86 |
| SISE | 1640 | 0,2237 | 5,41 | 569 | 0,2266 | 3,30 |
| EREGL | 1643 | 0,2111 | 4,86 | 569 | 0,2107 | 2,93 |
| TUPRS | 1643 | 0,2487 | 5,66 | 569 | 0,2210 | 3,17 |
| KCHOL | 1643 | 0,1591 | 3,85 | 569 | 0,1523 | 2,11 |
| SAHOL | 1642 | 0,0690 | 1,65 | 569 | 0,0552 | 0,76 |
| BIMAS | 1643 | 0,1308 | 3,13 | 569 | 0,1050 | 1,48 |

- 10 sembolün tamamı tam örneklemde ve 12 fold OOS'ta pozitif; en zayıf SAHOL (tam +0,069, OOS +0,055, t=0,76), en güçlü ASELS (+0,348 tam, +0,360 OOS).


**OOS / parametre komşuları / maliyet duyarlılığı:**

- ASELS tek sembol %70 IS / son %30 OOS (sabit H17 maker): IS işlem 1150, ort. 0,3681, t=7,17; OOS işlem 493, ort. 0,3013, t=3,11, DSR(N=194)=0,6344 → tek sembol OOS DSR 0,634 < 0,95 (havuz geçiyor, tek sembol geçmiyor).

| Giriş / tutma (maker) | İşlem | Net ort. | t |
|---|---|---|---|
| h9 / hold1 | 16565 | -0,1401 | -13,24 |
| h9 / hold2 | 16565 | -0,2171 | -16,48 |
| h13 / hold1 | 16435 | -0,1780 | -24,19 |
| h13 / hold2 | 16425 | 0,1346 | 8,60 |
| h17 / hold1 | 16425 | 0,2129 | 15,25 |
| h17 / hold2 | 16425 | 0,1728 | 9,64 |

- Kapanışa bitişik girişler (17:00→1 bar, 13:00→2 bar yani yine ertesi 13:00) pozitif; sabah/öğle erken çıkışlar negatif. Yani avantaj 'kapanıştan ertesi gün 13:00'e tutma' penceresinde.


| Tek işlem maliyeti (puan) | İşlem | Net ort. | t | DSR (N=194) |
|---|---|---|---|---|
| 0,10 | 16425 | 0,2129 | 15,25 | 1,000000 |
| 0,15 | 16425 | 0,1629 | 11,67 | 1,000000 |
| 0,21 | 16425 | 0,1029 | 7,37 | 0,999998 |
| 0,40 | 16425 | -0,0871 | -6,23 | 0,000000 |
| 0,60 | 16425 | -0,2871 | -20,55 | 0,000000 |

- Maliyet 0,21 puanda (BIST varsayılan gidiş-dönüş ~%0,21, `ui/bist_maliyet.py`) ort. +0,103, t=7,37, DSR 0,999998; 0,40 puanda ort. -0,087 → strateji düşük maliyet varsayımına bağımlı. Maker 0,10 varsayımı giriş/çıkışın limit/auction emriyle dolduğunu kabul eder; gerçek dolum ve kayma riski vardır.


## 5. Genel sonuç ve eksikler

- **Denenen aday:** 84 aday-veri kümesi × 2 ücret + 26 saat komşusu = N=194. Eşiği (DSR>=0.95 ve PBO<=0.10) **birlikte geçen tek aday:** BIST 4h 10 sembol havuzu, 17:00 kapanış → ertesi 13:00, 12 fold walk-forward; maker DSR 1,000 / PBO 0,000 (5690 OOS işlem, ort. +0,186 puan), taker DSR 0,99895 / PBO 0,000 (ort. +0,136).

- **Diğer tüm adaylar geçmedi.** ASELS 1h akşam maker tek satırı 12 fold ve global N=194'te DSR'yi geçmiyor (bu bir küçük örneklem/çoklu test yanılsamasıydı); BIST 1h havuz saat 18 sabit kuralı 12 fold OOS DSR 0,646 < 0,95. Binance 1d F1 kırılım DSR'yi geçiyor ama PBO 0,123 (aile) > 0,10; 4h F1'de PBO 0,849. Binance 1h tüm adaylar negatif.

- **Eksik/riskler:** (a) BIST 1h için 2024-01-02 öncesi veri yok; 4h geçmişi 2020-01-02'den. (b) Sonuç 10 mevcut büyük hisseyle sınırlı (hayatta kalma yanlılığı olabilir; delist olanlar yok). (c) Getiri 2020-2024'te güçlü, 2025-2026'da zayıf. (d) Maker 0,10 ve 13:00 dolum varsayımı gerçekçi değilse maliyet 0,40'ta strateji negatif. (e) Tek sembol OOS DSR geçmiyor; geçiş havuz düzeyinde. (f) Canlı emir/parametre yayını yok; `allow_real_orders` false, KILL_SWITCH yok.

- **Betikler:** `scripts/strateji_arastirma_2026_12_17.py` (ölçüm); veri: `users/kline/bist/*_max.csv` (git dışı).

