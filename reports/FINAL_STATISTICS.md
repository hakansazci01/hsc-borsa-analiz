# NİHAİ İSTATİSTİK RAPORU — 24.11.2026

> **Kapsam:** Tüm sistemi kapsayan bağımsız denetim + maliyet/doğrulama/statistik motoru düzeltmeleri.
> **Kısıt:** Gerçek emir YOK. `ui/order_gate.py` + `config.yaml → security.allow_real_orders: false` + edge kapısı fail-closed.
> **Bu rapor bir kârlılık iddiası değildir.** Aşağıdaki ölçümler mevcut veri/stratejiler için **NO-GO** diyor.

---

## 1. Karar özeti

| Kapı | Durum |
|---|---|
| Paper-only (config + env) | ✅ KAPALI (emir yok) |
| Edge kanıtı (`users/edge_verdict.json`) | ❌ **NO-GO** |
| 20-CHECK gate | ❌ #20 edge kontrolünde RED |
| Uygulama | ✅ ayakta (`/_stcore/health` → 200) |
| 4 arka plan süreci | ✅ çalışıyor |
| Testler | ✅ **87/87 pytest**, **68/68 run_all** |

---

## 2. Ölçülen istatistikler (gerçek kayıtlar)

Kaynak: `users/validation_report.json` (4 coin: BTC_TRY, ETH_TRY, XLM_TRY, DOGE_TRY; 970 bar/sembol; %60 eğitim / %40 test).

| Ölçü | Değer | Eşik | Sonuç |
|---|---|---|---|
| OOS net expectancy | **−0,3079 %/işlem** | > 0 | ❌ |
| OOS işlem sayısı | 259 | ≥ 30 | ✅ |
| Toplam net getiri | **−%79,746** | — | ❌ |
| En kötü OOS maxDD | **%20,67** | ≤ %20 | ❌ |
| DSR (Deflated Sharpe) | ölçülemedi (kayıtlı getiri serisi yok) | ≥ 0,95 | ❌ |
| PBO (CSCV) | ölçülemedi | < 0,10 | ❌ |
| Eğitimde kazanma oranı | **%0** (BTC/ETH/XLM test kayıtları) | > 0 | ❌ |

Doğrulama: `users/last_backtest.json` → 11 işlem, net **−₺41,87**, kazanma **%0**, maxDD **%56,2**, uyarı bayrağı açık.

Tarihsel gerçek işlemler (`trades.csv`): 19 işlem, 0 kazanan, net **−₺14,27**, komisyon ₺2,96. `performance_summary.csv`: iki hafta da 1 işlem / 0 kazanç / −₺0,07.

---

## 3. Maliyet matematiği (neden kısa vadeli mod çalışmıyor)

Gidiş-dönüş maliyet = komisyon 2×%0,15 + kayma 2×%0,10 + spread %0,10 = **%0,60**.

| Strateji | TP / SL | Başa baş kazanma oranı | Gözlenen | Sonuç |
|---|---|---|---|---|
| SÜREKLİ KÜÇÜK KAR (1s) | %0,8 / %0,5 | **%84,6** | — | Matematiksel olarak imkânsız |
| Günlük EMA50 pullback | %10 / %5 | **%37,3** | %14–40 (marjinal) | Kanıtlanmadı |

Sermaye kısıtı: ₺506 → %10 pozisyon **₺50,60**; BIST'te işlem başı asgari ₺5 komisyon = pozisyonun **%9,9'u**. Binance TR'de `stepSize`/`minNotional` toz kaybı **%14** (FORM örneği).

**Kaynaklar:** `config.yaml:66-70`, `ui/tr_scalper.py:47,110`, `docs/STRATEJI_ARASTIRMA_SONUCU.md:26-31,44-52,62-64,91-114`.

---

## 4. Dürüstleştirilen istatistik motoru

| Modül | Düzeltme |
|---|---|
| `borsa_bot/backtest.py` | Tek execution modeli (`next_close`), gerçek tarih ekseni, stop/TP tarih kayması kapandı, gap dolumu `min(stop, open)`, spread uygulanıyor, `max_positions` bağlanıyor, net metrikler yayınlanıyor |
| `ui/quant_lab.py` | Kendi backtest'i kaldırıldı; aynı motora delege; ATR stop eklendi |
| `ui/validation.py` | Purge ≥ `maxhold`(90), embargo, çakışmayan fold'lar, fold-gate look-ahead kaldırıldı, NET metrikler, veriye dayalı "Neden" |
| `ui/scientific.py` | PBO zaman hizalaması, stationary bootstrap, ≥30 işlem + Wilson CI, tam OHLC invariansları |
| `ui/trial_ledger.py` (yeni) | Append-only deneme defteri, etkin deneme sayısı (korelasyon özdeğeri), DSR/PBO tüm denemelerle, atomik edge verdict |
| `ui/order_gate.py` | İki anahtar **+** edge kanıtı; kanıt yoksa fail-closed NO-GO |
| `ui/check_gate.py` | 20. kontrol: edge kanıtı (DSR/PBO/OOS/DD/işlem sayısı) |
| `ui/risk_engine.py` | NET getiri + Wilson alt sınırı Kelly; iflas dahil Monte Carlo |
| `borsa_bot/data.py` | Kaynak etiketi, fallback logu, OHLC doğrulama, cache anahtarına kaynak |

---

## 5. Bağımsız doğrulama ve internet kaynakları

- Bağımsız AI denetimi (31 maddelik `DENETIM_PROMPTI.md` + derin analiz): paper-only garantisi **doğrulandı**, edge kanıtı **yok**.
- İnternet: ücretsiz BIST verisi **15 dk gecikmeli**; gerçek zamanlı veri **lisanslı** (Pay Düzey 1+ ≈₺353/ay). yfinance "possibly delisted" çoğu zaman boş scrape mesajı (yfinance issue #2902, 2026) — borsapy yedek kaynağı doğru yön.
- Literatür: basit teknik kurallar maliyet sonrası buy&hold'u yenemiyor (Wijesinghe 2026, SSRN); DSR/PBO/çoklu test düzeltmesi zorunlu (Bailey–López de Prado); maliyetler loss function içinde olmalı (Anghel 2022); maliyet-farkındalıklı filtre turnover'ı azaltıp net kârı geri getirebiliyor (Bysik & Ślepaczuk 2026).

---

## 6. Şeffaf kalan kısıtlar

1. Edge kanıtı olmadığı için **GO yok** — sayılar GO yapmak için ayarlanmadı.
2. DSR/PBO **ölçülemedi** çünkü kayıtlı ham getiri serisi yok; `trial_ledger` bundan sonra tüm denemeleri kaydedecek.
3. ₺506,33 → ₺5.525,35 sermaye sıçraması açıklanamadı; `reports/capital_ledger.csv` içinde `ACIKLANAMADI` olarak işaretli.
4. Lisanslı gerçek zamanlı veri, BIST algoritmik emir izni ve aylarca sürecek ileri paper testi bu raporun dışında; bunlar kullanıcı kararı/zaman gerektirir.
5. OneDrive altındaki `.streamlit/secrets.toml` konumu kullanıcı kararına bağlı (değerler okunmadı).

---

## 7. Bağımsız uzman denetimleri sonrası düzeltmeler (24.11 02:40)

Üç bağımsız uzman (istatistik formülleri, çalışma zamanı/entegrasyon, red-team fail-open) tarafından bulunan ve düzeltilen hatalar:

| Kaynak | Hata | Düzeltme |
|---|---|---|
| İstatistik | `permutation_test` null'u aynı çoklu kümeyi permüte ediyordu → p-değeri kayan nokta gürültüsü | Null sıfır-merkezli + +1 p-düzeltmesi; `null_std_sr` raporlanıyor |
| İstatistik | Block/stationary bootstrap gözlenen ortalamaya merkezli → p≈0,5 | Bootstrap girdisi `r - mean(r)` |
| İstatistik | `round_trip_cost` kaymayı 1× sayıyordu (10 bp eksik) | `2c + 2s + spread` (backtest ile birebir) |
| İstatistik | DSR'de N=defter, σ_SR=15 ızgara (tutarsız girdi) | Defterdeki TÜM seriler geçiriliyor; N ve σ aynı kaynak |
| İstatistik | PBO matrisi indeks kaybı + duplicate kolonlar | Tek aile (ızgara), indeks korundu, Domain izolasyonu (BIST ayrı dosya) |
| İstatistik | `purge≥maxhold` geometride kalmış, motora geçilmiyordu | Tüm `run_backtest` çağrılarına `max_hold` |
| İstatistik | `effective_n_trials` sonuç metriklerini benzerlik sanıyordu | Getiri serisi korelasyonuna geçildi; sonuç metrikleri çıkarıldı |
| İstatistik | Kalibrasyon kararı BSS'yi ters kullanıyordu | Karar yalnızca ECE ≤ 0,05; BSS ayrı `skill_flag` |
| İstatistik | MC'de iflas %10 pozisyonla erişilemezdi | `severe_loss_prob_pct` + `max_dd_p95` eklendi |
| Red-team | `write_edge_verdict(..., go=True)` NO-GO'yu override edebilirdi | Korumalı alanlar override edilemez (ValueError) |
| Red-team | Kapı yalnızca `/order` marker'larını kapsıyordu | **Default-deny**: bilinmeyen tüm yazma + `/withdraw`/`/transfer` RED |
| Red-team | NaN/Inf ve bayat verdict fail-open olabilirdi | `math.isfinite`, `pbo>=`, `abs(dd)`, 7 gün tazelik, `code_version` zorunlu |
| Çalışma zamanı | `quick_profit.cycle()` içinde tanımsız `time` → NameError, sessiz EMA50'ye düşüş | `import time` eklendi |
| Çalışma zamanı | 4 gate kontrolü exception'da fail-open | Hepsi fail-closed |
| Çalışma zamanı | Watchdog yöneticiyi izlemiyordu; panel yanlış PID fonksiyonu kullanıyordu | Watchdog 4 süreci izliyor; panel `process_state` kullanıyor |

**Son test durumu:** `pytest` **89/89**, `run_all` **68/68**, compile 0 hata, edge verdict **NO-GO** (korunuyor), paper-only + default-deny kapı doğrulandı. Mevcut NO-GO kararı değişmedi — düzeltmeler kapının yanlış GO üretmesini engelledi.

---

## 8. Kanıt tabanlı zeka ve sürekli araştırma (24.11 03:15)

"Sabit/sentetik skor" üreten yollar kaldırıldı:

- **`ui/evidence.py` (yeni):** Gerçek işlem getirilerinden net beklenti, Wilson alt sınırı, t-statistik, örneklem küçültmeli `p_edge` ve güven üretir. Veri yoksa `confidence=50`, `evidence_level="yok"` — asla yüksek güven iddiası yok.
- **`ui/insights.py::confidence`:** Artık %60 net işlem kanıtı + %25 gösterge uzlaşısı + %15 sinyal gücü. Kapanmış işlem yoksa güven **%55'i aşamaz**. Brüt `win_rate_pct` / keyfi return eşikleri kaldırıldı.
- **`ui/quant_lab.py::research`:** Gerçek veride sürekli tarama yapar; **başarılı + başarısız tüm denemeleri** trial ledger'a yazar, DSR (tüm defter), PBO/CSCV, Wilson/t-stat kanıtı hesaplar, `users/research_snapshot.json` + edge verdict üretir. Küçük örneklemli (2 işlemlik) "kazanan"lar aday olmaktan çıkarıldı (min 6/12 işlem).
- **`ui/autonomous.py::decide`:** OPEN kararı için artık `robust_count` yetmiyor — `edge_go`, DSR/PBO mevcudiyeti ve net kanıt güveni ≥%75 şart.
- **Trial ledger dedupe:** Deterministic ID ile aynı deneme her tur tekrar yazılmaz (defter şişmesi ve yanlış DSR cezası engellendi).
- **DSR aykırı değer düzeltmesi:** Kısa/sabit serilerin ürettiği devasa Sharpe'lar %2-%98 winsorize + üst sınır ile eklendi (gerçek veride eşik 1e15 → makul aralığa indi).

Son gerçek araştırma turu (tüm istatistikler birlikte) **NO-GO** verdi:

| Ölçü | Değer | Eşik | Sonuç |
|---|---|---|---|
| Kombinasyon / aday | 390 / 60 | — | keşif sürüyor |
| DSR | **0,000** (eşik 2,7657; N=390) | ≥ 0,95 | ❌ |
| PBO/CSCV | **0,333** (40 seri, 4 dilimli kaba CSCV) | < 0,10 | ❌ |
| En iyi aday OOS kanıtı | 9 işlem, güven **%39**, net **−%4,18** | ≥ %75, > 0 | ❌ |
| Edge kapısı | **NO-GO** | GO | ❌ (doğru) |

Düzeltmelerden önce DSR eşiği 1,12×10¹⁵ çıkıyordu (aykırı Sharpe'lar); winsorize + üst sınır ile **2,7657**'ye indi. PBO önce "ölçülemedi" diyordu; 12 gözlem + 4 dilimlik kaba CSCV ile **0,333** ölçüldü (8 dilim için veri yetersiz — bu açıkça not edildi).

Bu sonuç sistemin "kâr iddiası üretmediğini", yalnızca ölçtüğünü doğruluyor. Araştırma her 60 dakikada otomatik devam ediyor; yeni veri/parametre gelirse kanıt yeniden hesaplanıyor.
