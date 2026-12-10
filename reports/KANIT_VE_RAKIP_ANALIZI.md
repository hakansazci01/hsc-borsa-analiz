# KANIT EŞİKLERİ VE RAKİP ANALİZİ + PLAN

Tarih: 09.12.2026 · Durum: analiz + plan · **hiçbir eşik değiştirilmedi**

## 1) Dört eşik nereden geliyor, katı mı?

| Ölçü | Kaynak | Sektör standardı | Bizim eşik | Katılık |
|---|---|---|---|---|
| **DSR** (Deflated Sharpe Ratio) | Bailey & López de Prado (2014), *The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting and Non-Normality* | Kurumsal/akademik doğrulama; çoklu deneme sayısını cezalandırır | ≥ 0,95 | Profesyonel düzeyde normal; perakende botlarda neredeyse hiç yok |
| **PBO** (Probability of Backtest Overfitting) | Bailey, Borwein, López de Prado, Zhu | CSCV ile seçim yanlılığı olasılığı | < 0,1 | Kuramsal olarak makul ama en titiz küme; çoğu sistemde yok |
| **OOS net beklenti** | Walk-forward / holdout pratiği | Out-of-sample pozitif olmalı, maliyet sonrası | > 0 | Standart asgari |
| **İşlem sayısı** | İstatistik geleneği (örneklem büyüklüğü; t-test/CLT) | ≥ 30 tipik kural-of-thumb | ≥ 30 | Normal; daha fazlası daha iyi |

Başka bir deyişle: **perakende botlara göre çok katıyız; profesyonel standartlara göre normalin en temkinli ucundayız.**
DSR ve PBO bir "bot özelliği" değil, akademik yanlış-pozitif düzeltmesidir; Bitsgap/3Commas/Cryptohopper gibi platformların özellik listelerinde bu ölçüler görünmez.

## 2) Başkaları nasıl yapıyor?

Bitsgap/3Commas/Cryptohopper/WunderTrading/Cornix/Pionex karşılaştırmasından (07.12.2026):

- Ürünler **abonelik + hazır şablon bot** satar: GRID, DCA, BTD, LOOP, QFL, futures, COMBO.
- Öne çıkanlar: TradingView/webhook sinyal botları, **copy trading** (başka traderı kopyala), sinyal kanalları (Telegram/Discord), çoklu borsa, DEX (Hyperliquid vb.), demo hesap.
- Doğrulama tarafı zayıftır: çoğu **backtest getirisi** gösterir; DSR/PBO/walk-forward zorunluluğu yoktur.
- Kullanıcılar şablonları "ayarla ve çalıştır" diye kullanır; istatistiksel kanıt kullanıcıya sorulmaz.

Akademik/kurumsal taraf (quant.stackexchange tartışması, DSR makalesi):

- Gerçek değerlendirme **maliyetleri** (spread, komisyon, kayma, vergi) dahil **nakit-simülasyonu** ile yapılır.
- Akademik makalelerin "sürtünmesiz, sınırsız sermaye, her fiyattan işlem" varsayımları eleştirilir.
- Çok sayıda strateji denemek, en iyisini seçmek → **backtest overfitting**; DSR tam bunu düzeltir.

## 3) Onlarda olan, bizde olmayan

| Özellik | Rakiplerde | Bizde | Öncelik |
|---|---|---|---|
| DCA botu | ✅ (3Commas, Bitsgap, WunderTrading) | ❌ | Orta |
| Copy trading / sinyal pazarı | ✅ | ❌ (bilinçli: kanıtsız başkasının sinyalini kopyalamak bizim kanıt ilkemize aykırı) | Düşük |
| Futures / kaldıraç | ✅ | ❌ (spot long-only, bilinçli) | Düşük |
| TWAP / iceberg / POV icra | Kurumsal | ❌ (yalnızca maker/OCO) | Orta |
| Çoklu borsada canlı yönlendirme | ✅ | Kısmi (Binance TR canlı + Bybit salt-okunur) | Orta |
| DEX | ✅ | ❌ | Düşük |
| Hazır şablon bot + mobil UX | ✅ | Kısmi (APK + panel var, şablon bot yok) | Orta |
| Bildirim/push (FCM) | ✅ | Kod var, `google-services.json` yok | Orta |

## 4) Bizde olan, onlarda olmayan

- Merkezi emir kapısı + fail-closed varsayılan + HMAC onay zinciri.
- **DSR/PBO/walk-forward/OOS** kanıt kapısı; eşik geçmeden gerçek emir yok.
- Append-only denetim kayıtları, karar izi, pozisyon tezi/geçersizleştirme arşivi.
- Emir provası (gerçek filtrelerle, gönderimsiz), iki taraflı asistan kanıtları.
- Telegram canlı akışı + panel + EXE + APK (tam yerel yığın).
- Kâğıt-forward defteri ve benchmark (BTC tutma) karşılaştırması.

## 5) Bugünkü gerçek sayılar (neden kapı kapalı)

- DSR **0,003** · PBO **0,500** · OOS **−0,026** · işlem **13**
- Kâğıt-forward kanıtı NO-GO; paper net pozitif değil; maks drawdown eksik/geçersiz.

## 6) Neden hâlâ kâr yok? (kök nedenler)

1. Kâğıt-forward örneklemi küçük ve geçmişi kirli (bozuk fiyat kaydı; artık koruma var).
2. Strateji kalitesi: eski atak modu negatif beklenti; yeni kanıtlı RSI(2) adayı henüz yeni.
3. Gerçek işlem örneklemi yok → DSR/PBO gerçekçi şekilde hesaplanamıyor.
4. Küçük coinlerde likidite/kayma zararı; büyük coinlerde daha temiz ölçüm.
5. Maliyet: her işlem ~%0,2–0,75 tur maliyeti; sinyal bu maliyeti aşmalı.

## 7) PLAN

### Faz A (bu hafta, otonom) — kanıtı büyüt, kaliteyi artır
1. Kâğıt motoru yalnızca kanıtlı sinyallerle sürdür: RSI(2) BTC/ETH + maliyet-eşiği geçen adaylar.
2. Gece 03:30 taramasını genişlet: 2 sembol × daha fazla bar + parametre ızgarası + BTC tutma karşılaştırması (yapıldı, büyütülecek).
3. Pozisyon tezi kaydı tüm giriş/çıkışlarda zorunlu (yapıldı; kapsam genişletilecek).
4. Bozuk veri ve aşırı sıçrama korumalarını genişlet (yapıldı; diğer modüller denetlenecek).
5. Her gece `users/strategy_research.json` yenilenir; eşik geçen strateji olursa rapor.

### Faz B (1–2 hafta) — rakip boşluklarını kapat
6. DCA stratejisi (kâğıt önce): maliyet sonrası OOS testi, BTC tutma benchmarkı.
7. İcra kalitesi: maker-only yol, OCO genişletme, TWAP benzeri parçalı gönderim taslağı (gerçek emir kapalı).
8. Çoklu borsa: salt-okunur fiyat/derinlik kaynaklarını artır; canlı yönlendirme yalnızca kanıt sonrası.
9. Mobil: `google-services.json` olmadığı için FCM push çalışmıyor; alternatif yerel bildirim yolu.

### Faz C (kanıt oluşunca) — kademeli gerçek para
10. Eşikler geçilirse **ön yetki token'ı** ile otonom arm (senin yetkinle).
11. İlk gerçek işlem mikro boyut + sıkı limitler + günlük kayıp freni.
12. Gerçek dolum/kayma ölçümü → DSR yeniden hesap → boyut artışı.

### Yapılmayacaklar (bilinçli)
- Eşikleri "kapı açılsın" diye düşürmek.
- Kanıtsız kaldıraç/futures.
- Başkasının sinyalini kopyalayıp kanıtsız işlem.
- Makinenin kendini sınırsız yetkilendirmesi.

## 8) Başarı tanımı

- Kısa vade: 30+ kâğıt işlem, pozitif OOS, BTC tutma üstü alfa, DSR artışı.
- Orta vade: DSR ≥ 0,95, PBO < 0,1, pozitif OOS → kapı.
- Uzun vade: gerçek para testinde maliyet sonrası pozitif alfa + drawdown kontrolü.

Bu bir öneri/plandır; hiçbir eşik veya kapı parametresi bu dosyayla değişmez.
