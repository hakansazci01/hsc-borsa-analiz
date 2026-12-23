# Rakip / benzer sistem karşılaştırması — 2026-12

Salt araştırma; kod değişmedi. Ücretler ve özellikler hızla değiştiği için yalnız
doğrulanabilir/uzun süreli bilgiler yazıldı; doğrulanamayan alan "(kaynakta kontrol)".
Daha eski not: `docs/RAKIP_OZELLIK_KARSILASTIRMA.md`.

| Ürün | Bağlantı | Tür | Ücret modeli | Öne çıkan 2-3 işlev |
|---|---|---|---|---|
| Binance (global) | binance.com | Borsa + API | İşlem komisyonu | Spot/vadeli API, emir türleri (OCO dahil), geniş likidite |
| Binance TR | binance.tr | Türkiye borsası | İşlem komisyonu | TL çiftleri, TRY yatırma/çekme, mobil uygulama |
| Bybit | bybit.com | Borsa + API | İşlem komisyonu | Türev/spot API, bot pazarı, kopya işlem |
| TradingView | tradingview.com | Grafik + alarm | Abonelik | Alarm/webhook, strateji backtest'i, geniş gösterge kütüphanesi |
| 3Commas | 3commas.io | Bulut bot | Abonelik | Hazır bot şablonları (DCA, grid), çoklu borsa bağlantısı, paper hesap |
| CryptoHopper | cryptohopper.com | Bulut bot | Abonelik | Strateji pazarı, kopya işlem, mobil yönetim |
| Freqtrade | freqtrade.io | Açık kaynak | Ücretsiz | Python stratejileri, backtest/hyperopt, Telegram/Discord kontrol |
| Hummingbot | hummingbot.io | Açık kaynak | Ücretsiz | Market-making/arbitraj, çoklu borsa konektörü |
| OctoBot | octobot.online | Açık kaynak | Ücretsiz + bulut | Strateji eklentileri, web arayüzü, çoklu borsa |

> Not: Bu tablodaki ücret ayrıntıları ve bazı işlevler zamanla değişir; kesin fiyat
> için resmi sayfa kontrol edilmeli. Uydurma fiyat/özellik yazılmadı.

## (a) Bizde olup rakiplerde zayıf olan

| Konu | Neden | Öncelik |
|---|---|---|
| Yerel + şifreli kasa (AES-256-GCM + scrypt) | Anahtarlar bulut botuna verilmeden yerelde kalır (`ui/backup_crypto.py`, `ui/anahtar_kasasi.py`) | Yüksek |
| Fail-closed NO-GO emir kapısı | Tek merkezi kapı; kanıt yoksa gerçek emir yok (`ui/order_gate.py`) | Yüksek |
| BIST + VİOP verisi | Türkiye piyasası sayfaları (borsapy) + VİOP görünümü | Orta |
| Türkçe arayüz + yerel denetim izi | Panel ve raporlar Türkçe; audit JSONL yerelde | Orta |
| Kâğıt/gerçek ayrımı ve iki kişilik kilit | `allow_real_orders` + ortam onayı; kill/HALT üstün | Yüksek |

## (b) Onlarda olup bizde olmayan

| İşlev | Örnek ürün | Öncelik | Not (hangi dosya) |
|---|---|---|---|
| 7/24 bulut barındırma | 3Commas, CryptoHopper | Yüksek | Şu an Windows süreçleri (`launch_all.py`); sunucu kararı Hakan'da |
| Hazır strateji/bot şablon pazarı | 3Commas, CryptoHopper | Orta | `app_pages/laboratuvar.py`, strateji ailesi |
| Görsel backtest/optimizasyon | TradingView, Freqtrade | Orta | `app_pages/laboratuvar.py`, `ui/quant_lab.py` |
| Çoklu borsa konektörü | Hummingbot, OctoBot | Orta | `borsa_bot/exchanges/`, `ui/exchange_probe.py` |
| Kopya işlem / sosyal strateji | Bybit, 3Commas | Düşük | Kapsam dışı; gerçek para riski |
| Mobil push + uzaktan yönetim | CryptoHopper | Orta | `ui/fcm_push.py`, mobil onay ekranı |
| Paper trading hesapları | 3Commas | Orta | `backend/app/services/paper_engine.py` mevcut |

Hiçbir madde uygulanmadı; yalnız bu belge commit edilir.

## Durum güncellemesi (2026-12-23) — kod tarafında doğrulandı

| İşlev | Durum | Kanıt |
|---|---|---|
| Çoklu borsa konektörü | VAR | `borsa_bot/exchanges/` (binance_global, binance_tr, bist_araci_kurum, bybit, okx, kraken, dex) |
| Paper trading hesapları | VAR | `backend/app/services/paper_engine.py` |
| TradingView webhook | VAR | `ui/webhook_receiver.py` (yalnız sinyal kaydı, emir yok) |
| Mobil push | VAR | `ui/fcm_push.py` |
| Kopya işlem | KÂĞIT | `ui/copy_trading.py` (simülasyon; gerçek kopya kapsam dışı) |
| İleri emir türleri | VAR | OCO/bracket (`ui/order_gateway.py`), post-only (`ui/entry_orders.py`), TWAP/iceberg planı (`ui/execution_algo.py`) |
| Portföy risk | VAR | `ui/correlation_guard.py`, portföy risk sınırı, `check_gate.py` |
| Çizim → fiyat alarmı | EKLENDİ (bugün) | `ui/chart_alarm.py` + `app_pages/grafik_studio.py`; izleme defterine yazar, emir YOK |
| 7/24 bulut barındırma | KISMİ | Docker yığını çalışıyor; uzak AWS sunucusu bu oturumda erişilemiyor (22/443 kapalı) |
| Native mobil | VAR | `app/` Flutter (Windows + Android) |

Kalan gerçek boşluklar: mağaza dağıtımı/release imzası, uzak sunucuya dağıtım ve
gerçek para yetkisi (kanıt eşikleri geçmeden açılmaz).
