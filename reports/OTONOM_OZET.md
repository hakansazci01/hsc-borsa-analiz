# Otonom Sistem — Gerçek Durum Özeti

**Son güncelleme:** 2026-12-02 09:15:27  
**Kaynak:** Yerel karar kayıtları, gerçek Binance TR API ve işlem defteri. Tahmin/simülasyon değildir.

## 1. Sistem sağlığı

| Ölçü | Değer |
|---|---|
| Toplam otonom karar | 100 |
| OPEN kararı | 0 |
| CLOSED kararı | 100 |
| Son karar | **CLOSED** |
| Piyasa rejimi | ASAGI (bear) |
| Doğrulanmış kârlı edge | 0 |

## 2. Öngörü başarısı (self-test)

| Ölçü | Değer |
|---|---|
| Gerçek fiyatla test edilen öngörü | 20 |
| Doğru | 20 |
| Yanlış | 0 |
| İsabet oranı | **%100.0** |

> Her öngörü, bir sonraki turda gerçekleşen BTC fiyatıyla karşılaştırılır.

## 3. İşlem ve sermaye

| Ölçü | Değer |
|---|---|
| Gönderilen emir kaydı | 0 |
| Kapanmış işlem | 2 |
| Net K/Z | **-11.62 ₺** |
| Toplam komisyon | 0.0057 ₺ |
| Kullanılabilir bakiye | **1,567.55 ₺** |
| Açık pozisyon | Yok |
| İşlem defteri kaydı | 500 |

## 4. Neden işlem yok?

Son kararın gerekçesi: doğrulanmış kârlı strateji yok; edge kanıtı NO-GO (DSR/PBO/Net beklenti eşikleri); net işlem kanıtı zayıf (güven %35); ayı rejimi (-11.89%)

Sistem yalnızca **doğrulanmış edge + yukarı rejim** birlikte olduğunda işlem açar. Bu koşul sağlanmadığı için para riske atılmaz; bu bir arıza değil, kasıtlı korumadır.

## 5. Sektör araştırması — karlı botlar ne yapıyor?

222M gerçek işlemlik akademik çalışma (2026): karlı botların sırrı doğru tahmin değil **doğru giriş fiyatı** (execution). Perakende %51,3 isabetle kaybederken botlar %49,9 isabetle 133M $ kâr ediyor; ~%70'i erken giriş ve spread ödememekten (limit emir). Bizim sistemde execution, rejim filtresi, disiplin ve doğrulanmış backtest **mevcut**. Eksikler: BNB komisyon indirimi (açılabilir), short/futures (spot long only), kolokasyon (günlük stratejide gerekmez) ve sermaye büyüklüğü.

## 6. KOD KANITI — son değişiklikler

- Strateji: `ui/tr_scalper.py:154-166` `signal()` → `quant_lab.signals(frame,'pullback',(50,))`.
  1-dk RSI7/EMA9/20 TAMAMEN kaldırıldı. STOP-LOSS `:38` EMA50*0.97.
- DİNAMİK işlem: `ui/tr_scalper.py:90` `POSITION_PCT=0.10`, `:92-95` `position_size_try()`
  her alışta API bakiyesini çekip %10'unu kullanır (506 TL -> 50.6, 1000 TL -> 100 TL).
- DİNAMİK günlük limit: `ui/risk_brakes.py:25` `DAILY_LOSS_PCT=0.03`, `:79-83`
  gün başı bakiye * 0.03. TRAILING DD `:26` %8 (o günkü zirveden), `:87-97`.
- KÂR KORUMA: `ui/tr_scalper.py:PROFIT_LOCK_TRY=50.0`, +50 TL üzeri stop giriş üstüne.
- Frenler: 5 dk %5 çöküş -> 30 dk (`risk_brakes.py:28-30`).
- Config kilitleri: `ui/tr_scalper.py:53-59` enabled=false engeller; `:62-66` max_order_usdt
  config'den okunur, `:226-233` emirde uygulanır. STOP'a güvenilmez.
- Onay ifadesi: `ui/tr_scalper.py` `set_confirmed_phrase()` / `is_phrase_confirmed()` /
  `config_gate()` — `HSC-BINANCE-TR-ARM` doğrulanmadan enabled=true olsa bile RED.
  Test: `tests/test_live_guard.py::test_confirmation_phrase_gate` (doğru/yanlış/enabled=true).
- trades.csv: `ui/tr_scalper.py:285-294` her satışta 9 sütun yazar.
- İlk emir kontrolleri: config_gate → STOP → frenler → fiyat → step/minNotional →
  tutar limiti → imzalı POST (tek kapı: ui/order_gateway.py).

## 7. Ne zaman işlem yapılacak?

- BTC günlük kapanışı EMA50'nin üstüne geçmeli
- Hedef coin günlük EMA50 üzerinde pullback yapmalı
- Öngörü isabeti en az %40 olmalı
- O an motor kendiliğinden açılır, ₺50–100 limit emir atar ve deftere+bildirime yazar

---

Bu rapor her otonom analiz turunda otomatik yenilenir (`reports/OTONOM_OZET.md`).
