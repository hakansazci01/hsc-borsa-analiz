# KALİTE VE İŞLEVSELLİK KONTROL LİSTESİ

Tarih: 10.12.2026 · Yöntem: internet araştırması (bot değerlendirme kontrol
listeleri, MAE/MFE ve icra kalitesi, production-readiness) + kodda kanıt araması.
**Hiçbir eşik veya emir parametresi değiştirilmedi.**

## Kriter → bizde durum → kanıt

| # | Kriter | Durum | Kanıt |
|---|---|---|---|
| 1 | Maliyet sonrası backtest (komisyon, yay, kayma) | ✅ | `fee_model`, `pazar_korumasi.maliyet_pct`, ölçülmüş kayma n=38 |
| 2 | Walk-forward / OOS ve purge | ✅ | `strategy_tara` 70/30 + 6 blok purge, `rsi2_dayaniklilik` |
| 3 | Çoklu-test cezası (DSR / PBO) | ✅ | `order_gate.EDGE_THRESHOLDS` + `makine_denetimi` |
| 4 | Kilitli holdout | ✅ | `ui/locked_holdout.py` |
| 5 | Paper-forward canlı test | ✅ | `ui/olasilik_motor.py` + hash zincirli defter |
| 6 | Risk frenleri, kill-switch, HALT | ✅ | `risk_brakes`, `kill_switch`, merkezi kapı |
| 7 | Pozisyon boyutlandırma / Kelly | ✅ | `kar_odakli_strateji`, `risk_metrics` |
| 8 | Stop / hedef / OCO / trailing | ✅ | `oco`, `hard_stop`, `trailing_strategy` |
| 9 | Gerçek bakiye mutabakatı | ✅ | Binance TR `/open/v1/account/spot` salt-okunur |
| 10 | Emir ön doğrulaması (filtreler, minNotional) | ✅ | `ui/order_rehearsal.py` + panel "Emir Provası" |
| 11 | İcra algoritmaları (TWAP/iceberg) | ✅ | `ui/execution_algo.py` (salt plan) |
| 12 | Maker/taker maliyet analizi | ✅ | maker %0,1 / taker %0,2; maker her zaman diliminde üstün |
| 13 | İcra kalitesi (kayma, dolum) | ✅ kısmi | ölçülmüş kayma; maker dolum sayaçları |
| 14 | İşlem kalitesi (MAE/MFE) | ✅ | **yeni**: defterde `mae_pct`/`mfe_pct` + `snapshot()["trade_quality"]` |
| 15 | Strateji bozunma izleme | ✅ kısmi | `akilli_yaptirim` sembol bazlı kademeli kısıt |
| 16 | Bildirim / alarm | ✅ kısmi | Telegram canlı; FCM yapılandırması bekliyor |
| 17 | Çoklu borsa | ✅ kısmi | Binance TR canlı; Bybit salt-okunur çapraz kontrol |
| 18 | Futures / kaldıraç | ⛔ bilinçli yok | spot long-only tasarımı |
| 19 | Copy trading / sinyal pazarı | ⛔ bilinçli yok | kanıtsız kopyalama ilkeye aykırı |
| 20 | Defter bütünlüğü | ✅ | hash zinciri + prev_hash doğrulama testleri |
| 21 | Denetim izi | ✅ | `state_store.audit`, karar defteri, pozisyon tezi |
| 22 | Güncelleme mekanizması | ✅ | APK içi sürüm bildirimi; PC `update_checker` |
| 23 | Mobil uygulama | ✅ | APK uçtan uca test edildi (giriş, WebView, sekmeler, biyometri) |
| 24 | LAN dışı (hücresel) erişim | ✅ | HTTPS tünelleri; API/UI/genel internetten giriş doğrulandı |

## Sonuç

**İşlevsellik ve mühendislik kalitesi:** 24 kriterin 20'si tam veya kısmi kanıtlı
şekilde karşılanıyor; 2'si bilinçli olarak yok (futures, copy trading); 2'si
kullanıcı hesabı gerektiriyor (FCM push) veya altyapıya bağlı (çoklu borsa canlı).
Kâğıt-forward, OOS, DSR/PBO, kilitli holdout, hash zincirli defter ve fail-closed
kapı kombinasyonu perakende botların çoğunda bulunmaz.

**Kârlılık:** KANITLANMAMIŞ. DSR 0,001–0,002 · PBO 0,333–0,500 · OOS −0,037 ·
13 işlem. Bu nedenle gerçek sermaye kapısı kapalı (NO-GO) ve bu bilinçli bir
tasarım kararıdır.

**Eklenen son yetenek:** MAE/MFE tabanlı işlem kalitesi ölçümü
(`trade_quality`: ortalama MAE, MFE, net ve kâr yakalama oranı).
