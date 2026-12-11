# SİSTEM YETENEKLERİ — Forex EA / Algoritmik Bot Mimarisiyle Karşılaştırma

Kullanıcı, internetteki Forex uzman danışmanlarının (EA) çalışma
mimarisini paylaştı ve "bizim sistem böyle mi çalışıyor, tam olarak ne
yapabiliyor?" diye sordu. Bu belge net cevaptır.

## 1) Aşama aşama karşılaştırma

| EA aşaması | Bizde var mı? | Bizde nasıl? |
|---|---|---|
| **Veri toplama (milisaniye akışı)** | **Kısmen** | Binance TR salt-okunur bakiye + kamuya açık kline'lar; global Binance açık API; Yahoo (altın GC=F, gümüş SI=F); borsapy (BIST 804 hisse, 1dk stream buffer); Frankfurter (XAU/USD); makro bağlam. **MT4/MT5 tick akışı, VPS, milisaniye gecikme YOK.** |
| **Sinyal üretimi (indikatör + price action)** | **VAR, gelişmiş** | EMA9/20, RSI7, VWAP, ATR14, Bollinger, trend/mean-reversion, rejim tespiti, olasılık modeli (ridge), çoklu zaman dilimi uyumu, haber/KAP ağırlığı. Ayrıca **walk-forward + DSR + PBO + bootstrap güven aralığı** ile sinyalin şans olup olmadığı ölçülüyor. |
| **Risk kontrolü (bakiye, lot, %1 kuralı)** | **VAR, çok katmanlı** | Merkezi emir kapısı (çift kilit), kill-switch/HALT, edge kanıtı eşiği, günlük zarar limiti, drawdown freni, pozisyon boyutu (Kelly), kayma CUSUM, OFI/spread kontrolü, izinli sembol listesi, emir hız sınırı, kullanıcı limitleri, akıllı yaptırımlar (KÜÇÜLT/SOGUT/DURDUR). |
| **Emir iletimi (MT4/cTrader/API)** | **Kısmen — kullanıcı onaylı** | Gerçek emir yolu **yalnızca Binance TR kripto** için yapılandırılmış ve **kullanıcının açık onayı + düğmesi** ile çalışır. Otomatik gerçek emir YOK. BIST için broker anahtarı yok; altın/gümüş ve dünya hisseleri salt okunur. MT4/MQL5/cTrader entegrasyonu YOK. |

## 2) Strateji tipleri açısından

| Strateji | Bizde | Not |
|---|---|---|
| Trend takip | VAR | `cost_aware_strategy`, `trailing_strategy`, `regime_strategy`, `gunici_meanrev` — gerçek veride maliyet sonrası negatif çıktı |
| Scalping / kısa vadeli | TEST EDİLDİ | 1dk/5dk veri var; ama BIST gidiş-dönüş maliyeti %0,21 ve BTC mikro makas %0,0017 → perakende komisyonla kâr etmiyor |
| Grid (ızgara) | YOK | Eklenmedi; üstü açık tek yönlü trend riski nedeniyle tercih edilmedi |
| Arbitraj | YOK | İki broker arası eş zamanlı emir altyapısı yok |
| Olasılık rotasyonu / portföy | VAR | `olasilik_portfoy`, `yukselis_takibi`, `olasilik_motor` — 5 parçalı kurgusal pozisyon, ATR stop, zincir defter |
| Maker/spread (HFT mantığı) | KAĞIT SİMÜLASYON | `maker_spread` — gerçek emir defteri okunuyor ama maker komisyonu nedeniyle kotasyon açılmıyor |
| Kullanıcı koşullu kuralları | VAR | `kullanici_kurallari` + "Kurallarım" sayfası: fiyat/olasılık/öngörü koşulları, AL/SAT/BEKLE/HATIRLAT, limit, bildirim |

## 3) Çalışma şekli

- **7/24 mü?** Kripto tarafında fiyat okuma ve kağıt motor 7/24 çalışır (bilgisayar açık olduğu sürece). BIST verisi seans saatleriyle sınırlı. Forex 7/24 akışı yok.
- **Kesintisizlik:** Windows Startup kısa yolu + `HSC_KeepAlive` her 5 dakikada 5 süreci ve arayüz sağlığını kontrol eder; düşeni yeniden başlatır. **VPS yok** — bilgisayar kapanırsa bot durur (açılışta otomatik geri gelir).
- **Otonomi:** Kağıt taraf tam otonom (analiz, sinyal, pozisyon aç/kapat, defter). Gerçek para tarafı **kanıta bağlı**: merkezi kapı ancak DSR/PBO/OOS/örneklem eşikleri geçince ve insan arm anahtarı (ön yetki token'ı ya da panel onayı) verildiğinde tek emir açar; kapı varsayılan olarak NO-GO'dur.
- **Bildirim:** ntfy / Telegram / e-posta altyapısı var; kurallar tetiklenince kullanıcıya hatırlatma gönderilebiliyor.

## 4) Somut durum (son ölçüm)

- 48 arayüz sayfası, 433 arayüz modülü, 395 test dosyası
- Doğrulama **14/14 PASS**, QA **36 sayfa / 61 endpoint, 0 hatalı**
- Kapı: `paper_only=True`, `live_allowed=False`, karar **NO-GO**
- Canlı kağıt defter: zincir-hash'li, her işlem maliyet sonrası net
- Akıllı yaptırım: 5 coinin 4'ü KÜÇÜLT, 1'i UYARI (güven aralıkları negatif)

## 5) Yapamadığı şeyler (net sınır)

- MT4/MT5 EA veya MQL4/MQL5 kodu üretmez/çalıştırmaz.
- Forex kaldıraçlı işlem yapmaz; kaldıraç/teminat mevzuatı bu sistemde yok.
- Yurt dışı denetimsiz platformlara bağlanmaz.
- Kullanıcı onayı olmadan gerçek emir göndermez; para çekme/transfer asla yapmaz.
- "Garanti kâr" iddiası üretmez — tam tersi, negatif kanıtları gösterir.

## 6) Özet cümle

Bizim sistem, tarif edilen EA'ların **analiz + risk + sinyal + defter** kısmını kapsayan, hatta istatistiksel doğrulamayı (DSR/PBO/güven aralığı) onlardan daha açık yapan bir **kağıt üstü otonom sistemdir**; **gerçek emir iletimi ise kullanıcı onaylı kripto ile sınırlıdır**. HFT/VPS/MT4 altyapısı ve otonom gerçek para yoktur — bu bilinçli bir tercihtir, eksiklik değil.
