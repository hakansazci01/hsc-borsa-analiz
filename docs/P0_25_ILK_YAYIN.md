# P0-25 — İLK PARAMETRE SÜRÜMÜ: KOŞUM SONUCU

Dal `p0-edge-gate`, commit YOK. `allow_real_orders: false` değişmedi.

## Sonuç (kısa)
**YAYIN YAPILMADI.** Üç gerçek koşumda da kapı (`ui/parametre_kaynagi.kapi`,
eşikler `ui/order_gate.py:50-56`) geçmedi. `users/aktif_parametreler.json`
OLUŞTURULMADI. Canlı karar fail-closed kalır (P0-24 davranışı).

## Kullanılan veri
Kaynak: `ui/binance_tr_bot.klines` (Binance TR public mumları; ağ isteği,
trade isteği YOK). Script: `scripts/ilk_parametre_yayinla.py:93` `kosum`,
`:186` `main`.

| Koşum | Mum | Gerçek aralık | OOS işlem | DSR | PBO | OOS beklenti | Kapı |
|-------|-----|---------------|-----------|-----|-----|--------------|------|
| 1h, 3000 | 3000 | 2026-08-06 03:00 → 2026-12-09 02:00 | 13 | 0.000344 | 0.4722 | hesaplanamadı (9/4 bölme) | GEÇMEDİ |
| 15m, 3000 | 3000 | 2026-11-07 16:30 → 2026-12-09 02:30 | 10 | 0.051739 | 0.5556 | hesaplanamadı (7/3) | GEÇMEDİ |
| 5m, 3000 | 3000 | 2026-11-28 00:00 → 2026-12-09 02:35 | 18 | 0.001329 | 0.1151 | hesaplanamadı (12/6) | GEÇMEDİ |

Eşikler: işlem ≥ 30, DSR ≥ 0.95, PBO < 0.10, OOS net beklenti > 0,
eğitim/doğrulama ayrı (her üç koşumda sağlandı: 4 çakışmayan fold,
purge 30 / embargo 3 bar).

Kapıyı geçmeme nedenleri (gerçek sayılar):
1. İşlem sayısı 30'un altında (13 / 10 / 18) — 3000 mumluk pencerede
   ATR stop + %0.5-2 grid çok az çevrim üretiyor.
2. DSR 0.95'in çok altında (en iyi 0.0517) — 12 denemenin çokluluk düzeltmesi
   sonrası Sharpe şans seviyesinden ayrışmıyor.
3. PBO eşiğin üstünde (en iyi 0.115) — seçilen konfig OOS'ta sık sık alt yarıda.
4. OOS net beklenti hesaplanamadı: `ui/edge_senkron.oos_bolme` her iki tarafta
   ≥10 işlem istiyor; en iyi koşumda bölme 12/6.

## Dosyalar
- `scripts/ilk_parametre_yayinla.py` — tekrar çalıştırılabilir koşum:
  `PYTHONPATH="backend;." ./.venv/Scripts/python.exe scripts/ilk_parametre_yayinla.py [--dry] [--interval 15m] [--limit 3000]`
  Çıktı: sembol, aralık, fold seçimleri, aday değerler, DSR/PBO/OOS, kapı satırları.
- `tests/test_p0_25_ilk_yayin.py` — 8 test (ölçüm gerçek koddan, yayın/kapı gerçek).

## Neden değer uydurulmadı
`yayinla` yalnız kapı geçince yazar (`ui/parametre_kaynagi.py:162`). Kapı
geçmediği için dosya yok. Elle değer yazmak P0-25 kuralına aykırı.

## Açık maddeler
1. Canlı karar şu an durur (ATR/grid okuyan yol `ParametreKaynagiYok`).
   Kapıyı geçen bir sürüm için: daha uzun geçmiş (≥10 000 mum), farklı sembol
   (örn. ETH_TRY), ya da daha az deneme (ızgara daraltma) gerekir. Bunlar
   doğrulama tasarımı kararıdır — bu turda yapılmadı.
2. Strateji simülasyonu tek pozisyonlu, grid + ATR stop; komisyon/yay/kayma
   `COST_PCT = 0.20` tur başına düşülüyor (`scripts/ilk_parametre_yayinla.py:43`).
3. PBO matrisi test dilimi bar getirileriyle kurulur (hizalı); klasik CSCV
   işlem getirileriyle değil — not edildi.
