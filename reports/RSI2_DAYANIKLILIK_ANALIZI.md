# RSI(2) DAYANIKLILIK ANALİZİ

Tarih: 09.12.2026 · Veri: Binance public 1h, **3000 bar** (~125 gün) · 6 ardışık blok
Parametre: RSI(2) < 10 al · hedef %2 veya 8 bar · maliyet sonrası
Kaynak: `scripts/rsi2_dayaniklilik.py` → `users/strategy_robustness.json`

## Sonuç: edge var ama maliyete duyarlı

| Tur maliyeti | BTC toplam | BTC pozitif blok | ETH toplam | ETH pozitif blok |
|---|---:|---:|---:|---:|
| %0,2 (iyimser) | **+65,10** | 6/6 | **+78,62** | 6/6 |
| %0,5 (ölçülen model) | **+21,60** | 3/6 | **+38,42** | 6/6 |
| %0,75 (muhafazakâr) | **−14,65** | 1/6 | **+4,92** | 3/6 |

Yorum:
- **ETH sinyali BTC'den daha dayanıklı.** %0,5 maliyette bile 6/6 blok pozitif.
- **BTC sinyali maliyete çok duyarlı.** %0,75'te negatife dönüyor.
- Yani kâr için tek başına sinyal yetmez: **maliyet düşürmek en büyük kaldıraştır.**

## Araştırma notları (09.12.2026, Firecrawl)

1. **Purged/embargoed çapraz doğrulama** (López de Prado, *Advances in Financial Machine Learning*, böl. 7): zaman serisinde normal K-fold sızdırır; etiket ömrü kadar "purge", test bloğundan sonra kısa "embargo" gerekir. Kombinatoryal versiyon (CPCV) tek geçmişten çok sayıda test yolu üretir. → Uygulandı: blok sınırını aşan işlemler sayılmıyor.
2. **Maker icrada ters seçim (adverse selection):** limit emir tam da fiyat aleyhine giderken dolar; dolan emir "seçilmiş" bir olaydır, kaç dolumun boşa gittiğini göstermez. → Maker fiyatını en iyi kotasyonun bir tick içinde tut, aleyhe hareket edince iptal/yenile, derin fiyatta bekletme.
3. **Kelly ve risk of ruin:** tam Kelly büyük drawdown üretir; edge belirsizken kesirli (½–¼) Kelly standarttır. → Bizim edge tahmini belirsizken pozisyon boyu en fazla ¼ Kelly olmalı; günlük kayıp freni bunun üstünde.

## Zaman dilimi karşılaştırması (3000 bar, 6 blok)

%0,5 tur maliyetiyle (ölçülen model):

| Zaman | BTC toplam | BTC pozitif blok | ETH toplam | ETH pozitif blok |
|---|---:|---:|---:|---:|
| 15m | −3,04 | 2/6 | +3,56 | 3/6 |
| 1h | +21,60 | 3/6 | +38,42 | 6/6 |
| **4h** | **+82,92** | **6/6** | **+136,04** | **6/6** |

Sonuç: **4h en dayanıklı zaman dilimi.** Kısa vadede maliyet zorunlu zarar; kâğıt sinyal orta-uzun vadeye kaymalı.
4h satırı **purged** (López de Prado): blok sınırını aşan işlemler sayılmaz, çift sayım/veri sızıntısı yok.

## Şablon stratejilerle karşılaştırma (4h, %0,5 maliyet, OOS)

| Strateji | BTC OOS | BTC alfa | ETH OOS | ETH alfa |
|---|---:|---:|---:|---:|
| **rsi2_rev (bizim aday)** | **+13,43** | **+39,19** | **+23,52** | **+44,85** |
| ema_trend | +7,31 | +33,08 | −0,49 | +20,84 |
| mom_24 | +1,85 | +27,61 | −33,07 | −11,74 |
| bb_dip | −26,43 | −0,66 | +9,90 | +31,23 |
| **DCA (rakiplerin sattığı şablon)** | **−28,38** | −2,61 | **−10,61** | +10,72 |

Not: DCA'da isabet oranı yüksek görünse de net negatif çıktı (kaybedenler kazananlardan büyük).
Yani piyasadaki popüler şablon, bizim RSI(2) adayımızdan daha iyi değil.

## Varyant yarışı (7 varyant · 2 sembol · 2 zaman dilimi · 6 purged blok · %0,5 maliyet)

`scripts/rsi2_varyant.py` → `users/strategy_variants.json`

| Varyant | BTC 4h | ETH 4h | BTC 1h | ETH 1h |
|---|---:|---:|---:|---:|
| **hedef %3 / 12 bar** | **+108,99** | **+177,84** | **+33,92** | **+65,13** |
| temel 10/2/8 | +85,18 | +136,89 | +20,66 | +37,79 |
| giriş RSI<5 | +49,34 | +78,38 | +17,94 | +20,79 |
| trend SMA200 | +27,23 | +52,63 | −0,67 | +2,92 |
| trend + hedef3 | +35,38 | +79,30 | +6,07 | +14,56 |
| stop %3 | −52,62 | −57,25 | −18,08 | +10,04 |
| trend + stop | +12,81 | +13,26 | −4,32 | −6,12 |

Kazanan **hedef %3 / 12 bar** dört ölçümün dördünde de birinci, 6/6 pozitif blok.
Trend filtresi ve sert stop-loss mean-reversion'da OOS'u DÜŞÜRÜYOR (stop, dönüşten
önce zararı kilitler) — bu yüzden eklenmedi. Parametre `ui/rsi2_rev.py`'de
`TARGET_PCT=3.0, MAX_BARS=12, MAX_SAAT=48` olarak güncellendi (paper-only).
Bu 7 ek deneme çoklu-testtir; DSR/PBO cezası kapıda uygulanır.

## DCA varyant yarışı (5 varyant · 2 sembol · 4h · 6 purged blok)

`scripts/dca_varyant.py` → `users/dca_variants.json` · en iyi DCA varyantı:

| Maliyet | BTC en iyi DCA | ETH en iyi DCA | RSI2 aynı çerçevede |
|---|---:|---:|---:|
| %0,5 (taker) | +3,24 (her6/%2, 4/6 blok) | +42,11 (her6/%2, 4/6) | +108,99 / +177,84 (6/6) |
| %0,2 (maker) | +14,95 | +57,71 | ~+125 / ~+180 |

Sonuç: DCA ayarlanınca hafif pozitif olabiliyor ama **RSI(2)'nin çok gerisinde** ve
blokların yalnızca 4/6'sında pozitif. DCA kâğıt motora **eklenmedi**.

## Maker maliyet etkisi (RSI2, 4h, %3/12 bar)

| Tur maliyeti | BTC | ETH |
|---|---:|---:|
| %0,2 (maker) | +125,38 (6/6) | +180,39 (6/6) |
| %0,3 | +111,98 (6/6) | +165,89 (6/6) |
| %0,5 (taker) | +108,99 (6/6) | +177,84 (6/6) |

Not: canlı veri her koşuda kaydığı için koşular arası karşılaştırma yaklaşıktır;
aynı koşu içinde maliyet farkı doğrusal ve nettir. Yön: **maker icra ≈ %0,1 maliyet
tasarrufu × işlem sayısı** (~+13 puan / 0,1%). Maker-only hedefi bu yüzden öncelikli.

## Maker vs Taker icra simülasyonu (1h OHLC, 3000 bar, 6 blok)

`scripts/maker_icra.py` → `users/maker_execution.json`

RSI(2) sinyalinde taker hemen kapanıştan alır; maker kapanışın 2 bp altına post-only koyar ve sonraki 3 barın en düşüğü değerse dolar (giriş maker %0,1 + çıkış taker %0,2 = %0,3). Dolmazsa işlem yok.

| Sembol | Yol | İşlem | Toplam | Ort/işlem | İsabet | Pozitif blok |
|---|---|---:|---:|---:|---:|---:|
| BTC | taker | 121 | +34,08 | +0,282 | %48 | 6/6 |
| BTC | **maker** | 117 | **+74,39** | **+0,636** | **%68** | 6/6 |
| ETH | taker | 117 | +65,70 | +0,562 | %58 | 6/6 |
| ETH | **maker** | 113 | **+89,30** | **+0,790** | %64 | 6/6 |

Maker dolum oranı ~%96,7. Kazanç yalnızca komisyondan değil, **daha iyi giriş fiyatından** geliyor.
Uyarı: simülasyon kuyruk pozisyonunu yok sayar (iyimser dolum); buna rağmen 6/6 blok.
Sonuç: maker girişi RSI(2) için öncelikli uygulanacak icra yöntemidir.

Çoklu zaman dilimi (aynı yöntem, 3000 bar, 6 blok):

| Zaman | BTC taker | BTC maker | ETH taker | ETH maker | Dolum oranı |
|---|---:|---:|---:|---:|---:|
| 15m | +13,06 | **+30,11** | +20,01 | **+42,92** | %91–95 |
| 1h | +34,08 | **+74,39** | +65,70 | **+89,30** | %96–97 |
| 4h | +111,24 | **+119,90** | +180,03 | **+191,76** | %94–96 |

Maker her zaman diliminde taker'ı geçiyor; dolum oranı %91–96. 4h hem en yüksek mutlak
getiri hem en yüksek dolum oranına yakın. 15m'de maker göreli kazancı büyük ama mutlak
edge küçük ve maliyete hassas.

**Kâğıt motorda uygulandı:** RSI(2) sinyali artık hemen almaz; 4h kapanışın 2 bp
altına post-only limit koyar. Sonraki 4h barının low'u limitin 1 bp altına inerse
dolum sayılır (kuyruk pozisyonu muhafazakâr), 12 saat içinde dolmazsa emir iptal
edilir. Tümü `slots`, korelasyon ve fiyat sağlığı kontrollerinden geçer; sır/bakiye
yazılmaz. (`ui/rsi2_rev.py`, `ui/olasilik_motor.py`)

## Bootstrap güven aralığı (4h, %3/12 bar, %0,5 maliyet, 5000 örneklem)

`scripts/rsi2_bootstrap.py` → `users/rsi2_bootstrap.json`

| Sembol | İşlem | Ort/işlem | %95 GA | P(ortalama>0) | İsabet |
|---|---:|---:|---|---:|---:|
| BTC | 113 | +0,9844% | [0,7406 · 1,2406] | 1,0 | %68,1 |
| ETH | 120 | +1,4937% | [1,1816 · 1,8304] | 1,0 | %71,7 |

Yorum: işlem başına maliyet sonrası ortalama getiri, 95% güvenle SIFIRIN ÜSTÜNDE.
Sınırlar: bootstrap işlemleri bağımsız varsayar (otokorelasyon yok sayılır); varyant
sayısı fazla olduğu için çoklu-test cezası (DSR/PBO) yine kapıda uygulanır.

## Kâr matematiği (duygu değil, sayı)

Tur başına işlem başına beklenti (BTC, 145 işlem):
- %0,2 maliyetle ≈ +0,45%/işlem
- %0,5 maliyetle ≈ +0,15%/işlem

Kaba büyüme modeli (tek işlem, tam sermaye değil, parça başına):
`beklenen kazanç = işlem başına net% × pozisyon büyüklüğü × işlem sayısı`
- ₺266 sermaye, %0,5 maliyet, ETH ≈ +0,29%/işlem, 134 işlem/125 gün:
  tam sermaye varsayımıyla kabaca +₺100 (bileşik değil, üst sınır).
- Gerçekte sermayenin bir kısmı pozisyonda olur; mutlak kazanç daha küçüktür.
- **Büyük para ancak sermaye büyüyünce gelir**; bu senin kararın (para yatırma/çekme).

## Eksik yanlar (araştırma + ölçüm)

| # | Eksik | Neden önemli | Durum |
|---|---|---|---|
| 1 | Yeterli forward örneklem | DSR/PBO için ≥30 işlem gerekli; şu an 13 | Kâğıt motor çalışıyor |
| 2 | Maliyet optimizasyonu (maker) | Edge'in çoğu komisyon+yay+kaymada eriyor | ❌ yapılmadı |
| 3 | BTC dışı sembollerde geniş örneklem | ETH daha dayanıklı | Kısmi (BTC+ETH) |
| 4 | Çoklu zaman dilimi doğrulaması | 1h tek başına yeterli kanıt değil | ❌ |
| 5 | DCA stratejisi | Rakiplerde var, çeşitlendirme sağlar | ❌ |
| 6 | İcra algoritmaları (TWAP/iceberg) | Büyük emirlerde kaymayı azaltır | ❌ |
| 7 | Çoklu borsada canlı yönlendirme | Likidite/arbitraj | Salt-okunur (Bybit) |
| 8 | Mobil push bildirimi | Uzaktan haberdar olma | `google-services.json` yok |
| 9 | Aktif parametre kaynağı | ATR stop satırı uyarı veriyor | ❌ kaynak yok |
| 10 | Temiz kâğıt-forward geçmişi | Eski bozuk kayıtlar kanıtı kirletiyor | Yeni koruma var, geçmiş silinmedi |

## Yapılacaklar (öncelik sırası)

1. **Maliyet düşür**: maker-only RSI2 varyantı ölç; gerçek maker komisyonuyla (%0,1–0,2) tekrar test et.
2. **ETH ağırlıklı** kâğıt-forward biriktir (en dayanıklı sinyal).
3. **15m ve 4h** zaman dilimlerinde aynı testi koş (dayanıklılık kanıtı).
4. DCA kâğıt stratejisini ekle ve aynı benchmarkla ölç.
5. Yeterli örneklem + DSR ≥0,95 + PBO <0,1 oluşursa **ön yetki token'ınla** arm (senin yetkin).
6. İlk gerçek işlem mikro boyut + günlük kayıp freni + ölçülen kayma ile.

## Dürüst sınır

Bu analiz **öneri**dir; `live_allowed=false`. Geçmiş blok performansı geleceği garanti etmez.
Kapı parametreleri bu raporla değişmez.
