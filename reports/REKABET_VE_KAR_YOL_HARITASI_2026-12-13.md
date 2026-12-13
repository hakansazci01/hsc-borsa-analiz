# REKABET ANALİZİ VE KÂR YOL HARİTASI

Tarih: 13.12.2026 · Yöntem: rakip ürün siteleri ve açık kaynak dokümanları
doğrudan okundu (3Commas, Bitsgap, Freqtrade, Hummingbot) + kendi kod/defter
envanterimiz. **Emir kapısı NO-GO; bu rapor onu değiştirmez.**

## 1) Kâr merkezinin GERÇEK durumu (defterden)

Kaynak: `users/olasilik_motor_ledger.jsonl` (206 kapanmış kâğıt işlem) +
`ui/strateji_karnesi`.

| Ölçüm | Değer |
|---|---|
| Kapanmış işlem | 206 |
| Toplam net | **−%336,3** |
| Kazanan / kaybeden | 30 / 176 (kazanma %14,6) |
| En büyük kayıp kaynağı | **izleyen stop: 84 işlem, ortalama −%3,97 → toplam −%333,1** |
| Zaman aşımı | 82 işlem, ortalama −%0,26 |
| RSI2 hedef/çıkışları | 13 işlem, ortalama −%0,33 (IZLE) |
| Karne | `genel = DUR` (n=191), `rsi2_rev = IZLE` (n=13), `dca = YETERSIZ` |

**Yorum:** Kaybın neredeyse tamamı, kaybeden pozisyonların 1.5 ATR'lik ilk stop
mesafesiyle −%4 civarında kapanmasından geliyor. Yani sorun yalnız çıkış değil,
**giriş kalitesi**: pozisyonlar kazanma olasılığı düşük yerlerde açılıyor.
Bu turda ayrıca **karne `DUR` iken yeni giriş açılmasını engelleyen fren**
motorun gerçek giriş yollarına (genel, RSI2, DCA) bağlandı ve test edildi.

## 2) Rakipler ne sunuyor? (13.12.2026 itibarıyla)

### 3Commas (ticari bulut platform)
- Hazır bot tipleri: **DCA, Grid, Signal (TradingView webhook), Smart Trade,
  Terminal, Arbitraj**; AI destekli **QuantPilot** (strateji üret/test/optimize).
- **Backtest**: 1 dakikalık mumlar + 11 gösterge; strateji kütüphanesi.
- Çok borsa (10+), mobil uygulamalar (iOS/Android), Trading Journal, sinyal
  marketi, topluluk, 7/24 bulut çalışma.
- **Kanıt kapısı YOK**: botun kârlılığı kullanıcının stratejisine bağlı; platform
  kârı garanti etmez.

### Bitsgap (ticari bulut platform)
- **8 bot**: Grid, DCA, BTD (dip alımı), LOOP, QFL + futures (DCA, Grid, COMBO).
- 17 borsa, demo trading, AI sohbet asistanı, terminal, portföy paneli.
- Pazarlama metrikleri büyük (ör. "Grid 30 gün ortalama %11") ama bunlar
  seçilmiş sonuçlar; bağımsız doğrulama ve maliyet sonrası kanıt sunmuyor.

### Freqtrade (açık kaynak)
- Strateji: Python doğrudan; **backtest, hyperopt (ML), FreqAI (ML modelleri),
  dry-run (paper), live**, Telegram/WebUI/REST/webhook kontrolü.
- 10+ spot borsa + futures, lookahead/recursive analiz, plotting.
- **Avantajı:** esneklik. **Eksik:** hazır kâr kapısı/kanıt zorlaması yok.

### Hummingbot (açık kaynak)
- **Piyasa yapıcılığı** odaklı; 416 borsa/DEX bağlayıcısı, strateji framework'ü,
  API sunucusu, yeni **Condor** AI ajan ortamı.
- Likidite/emir defteri odaklı; portföy kâr kanıtı kullanıcıya kalmış.

## 3) Karşılaştırma: bizde ne var, ne yok?

| Kategori | HSC | Rakiplerin standardı | Bizim durum |
|---|---|---|---|
| Kanıt kapısı (DSR/PBO/OOS) | ✅ gerçek kapı | ❌ yok | **Lideriz** |
| Maliyet sonrası NET + model | ✅ fee/spread/slippage | Basit sabit %0.1 | **Lideriz** |
| Denetim izi (hash zincir) | ✅ | Zayıf | **Lideriz** |
| Paper-only disiplin | ✅ | Demo modu var | Eşit/üstün |
| İstatistik araçları | ✅ walk-forward, purged CV, MC, HAC | Nadiren | **Lideriz** |
| Hazır strateji sayısı | ~3 (RSI2, DCA, grid) | 6-10 bot tipi | 🔴 Gerideyiz |
| Borsa sayısı (canlı) | 1 (Binance TR) | 10-17 | 🔴 Gerideyiz |
| 7/24 bulut çalışma | ❌ yerel | ✅ | 🔴 Gerideyiz |
| Backtest/optimizasyon UX | Güçlü istatistik, zayıf UI | Görsel + hyperopt | 🟡 Orta |
| Mobil uygulama | ✅ Flutter | ✅ | Eşit |
| AI asistan | İskelet (inference 429) | Ürünleşmiş | 🟡 Gerideyiz |
| Copy/social/marketplace | ❌ | ✅ | 🟢 Bilinçli olarak kapsam dışı |
| Futures | Kapsam dışı | ✅ | 🟢 Bilinçli |
| BIST + TRY derinliği | ✅ | ❌ | **Lideriz** |
| Vergi/lot raporu | ✅ FIFO/LIFO/HIFO + ülke | Nadiren | **Lideriz** |

## 4) Kâr için ne eklemeliyiz? (öncelik sırasıyla)

### P0 — kanıtlanmış kârı arayan çekirdek
1. **Giriş kalitesi** (en büyük etki): her giriş için maliyet sonrası beklenen
   getiri kanıtı; rejim filtresi (düşüş trendinde alım yok); korelasyon tavanı
   (var); sinyal başına güven aralığı.
2. **Çıkış politikası**: MFE'ye göre sıkılaşan izleyen stop (kâr verdikçe daral),
   +1R'de başabaş (var), kısmi TP, daha kısa zaman aşımı, "zararı büyütme" yasağı.
3. **Strateji karnesi freni** (✅ bu turda bağlandı): `DUR` → yeni giriş yok.
4. **Kâr atıf analizi**: sembol / strateji / çıkış nedeni / rejim bazında beklenti
   ve maliyet ayrıştırması (panoda tek ekran).
5. **Kağıt-gerçek dolum farkı**: paper dolum varsayımını gerçek emir defteri
   hareketiyle karşılaştır (queue modeli var) ve sapmayı raporla.

### P1 — strateji çeşitliliği (rakiplerin en güçlü olduğu alan)
6. Trend takip (Donchian/EMA pullback) + aralıkta grid + maker piyasa yapıcılığı
   (Hummingbot'un çekirdeği) + DCA birikim: her biri **ön-kayıtlı** hipotezle,
   walk-forward ve DSR/PBO kapısından geçmeden aktif olmasın.
7. **Rejim bazlı sermaye dağıtımı**: yükseliş/ düşüş/ yatay rejimine göre strateji
   seçimi (market_regime var; karar bağlantısı güçlendirilecek).
8. Portföy ısı haritası: toplam risk, korelasyon, sembol konsantrasyonu.

### P2 — yürütme ve ölçek
9. Çok borsa canlı yönlendirme (OKX/Kraken adapterleri herkese açık; canlı için
   kullanıcı API anahtarı).
10. 7/24 barındırma (VPS veya ev sunucusu) + watchdog (waatchdog var).
11. Mobil-parite ve push bildirimleri (FCM anahtarı kullanıcıda).

### P3 — ürünleşme (kâr kritik değil)
12. AI yorum asistanı (inference anahtarı), trading journal görselleri, eğitim.
13. Copy/social/marketplace: bilinçli olarak sonra.

## 5) Yol haritası (öneri)

| Hafta | İş | Kanıt |
|---|---|---|
| 1 | P0.1-4: giriş filtresi, çıkış iyileştirmesi, atıf panosu, karne freni | tam test paketi + 14 gün paper forward |
| 2-3 | P1.6-8: 2 yeni strateji (ön-kayıtlı), rejim dağıtımı, portföy ısı haritası | her strateji OOS + DSR/PBO raporu |
| 4 | İki borsada aynı motorla paper çalıştırma | çapraz doğrulama |
| 5+ | Canlı yönlendirme / 24-7 / mağaza | kullanıcı anahtarları |

## 6) Değişmeyecekler
- Emir kapısı varsayılan **NO-GO**; kanıt eşikleri ve insan onayı olmadan açılmaz.
- Sırlar repoya girmez; kullanıcı verisi yerelde kalır.
