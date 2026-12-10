# HSC Borsa Analiz - Eksik Özellikler Analizi ve İyileştirme Planı

## Mevcut Durum Özeti

HSC Borsa Analiz uygulaması, BIST 100 hisseleri için çalışan bir **Streamlit tabanlı** karar destek paneli olarak çalışıyor. Mevcut durum:

✅ **Çalışan Özellikler:**
- Streamlit tabanlı web arayüzü (26 sayfa)
- BIST 100 hisseleri için canlı veri akışı (WebSocket)
- Temel teknik göstergeler (RSI, MACD, EMA, Bollinger Bands)
- Paper trading simülasyonu
- Risk yönetimi (Kelly, Monte Carlo, VaR)
- Backtesting motoru (Walk-forward optimization)
- Karar denetim kaydı (audit log)
- Temel mobil uyumlu Flutter uygulaması
- WebSocket tabanlı real-time iletişim
- In-memory SQLite veritabanı

**❌ Eksik/Kritik Hatalar:**
1. **Gerçek para işlemi kapalı** - NO-GO modunda, kanıt tabanlı onay sistemi hazır ama canlı veri/emir yok
2. **Veritabanı I/O hatası** - Dosya tabanlı SQLite I/O hatası veriyor (in-memory çözüldü)
3. **SQL text() hataları** - Raw SQL sorguları `text()` wrapper gerektiriyor (çoğu düzeltildi)
4. **TA-Lib eksik** - Python TA-Lib kütüphanesi kurulu değil (fallback kullanılıyor)
5. **Forex API anahtarları yok** - TwelveData/AlphaVantage API anahtarları eksik

---

## Eksik Özellikler Analizi (Modern Platform Standartlarına Göre)

### 1. 📊 **Gelişmiş Grafik ve Teknik Analiz** ❌ **EKSİK**
| Özellik | Mevcut | Gerekli | Öncelik |
|---------|--------|---------|---------|
| Çoklu zaman dilimi (1m, 5m, 15m, 1h, 4h, 1d) | ❌ Sadece 15m | ✅ Tüm timeframe'ler | 🔴 Kritik |
| Çizim araçları (Trend çizgisi, Fibonacci, Pitchfork) | ❌ Yok | ✅ TradingView seviyesi | 🔴 Kritik |
| 100+ teknik indikatör | ❌ Sadece 4 (RSI, MACD, EMA, BB) | ✅ 100+ | 🔴 Kritik |
| Pine Script / Custom indikatör desteği | ❌ Yok | ✅ TradingView seviyesi | 🟠 Yüksek |
| Chart replay / Bar replay | ❌ Yok | ✅ FX Replay seviyesi | 🟠 Yüksek |
| Multi-chart layout (Grid) | ❌ Tek chart | ✅ 4-8 chart grid | 🟠 Yüksek |
| Volume profile / Order flow | ❌ Yok | ✅ Bookmap seviyesi | 🟢 Orta |

### 2. 📈 **Sipariş ve Portföy Yönetimi** ⚠️ **KISMİ**
| Özellik | Mevcut | Gerekli | Öncelik |
|---------|--------|---------|---------|
| Gelişmiş sipariş tipleri (OCO, Bracket, Trailing) | ❌ Sadece Market/Limit | ✅ Tüm sipariş tipleri | 🔴 Kritik |
| Koşullu alarm (Fiyat + İndikatör) | ❌ Sadece fiyat alarmı | ✅ TradingView seviyesi | 🔴 Kritik |
| Portföy analitiği (Sektör, Beta, Correlation) | ⚠️ Temel | ✅ IBKR seviyesi | 🟠 Yüksek |
| Vergi raporu (Matrah, Stopaj, GVKY) | ❌ Yok | ✅ IBKR seviyesi | 🟠 Yüksek |
| Hesap özeti (Margin, Buying Power) | ❌ Yok | ✅ IBKR seviyesi | 🟢 Orta |

### 3. 🔬 **Backtest ve Strateji** ⚠️ **KISMİ**
| Özellik | Mevcut | Gerekli | Öncelik |
|---------|--------|---------|---------|
| Visual strategy builder (No-code) | ❌ Yok | ✅ Option Alpha / ZeroStake seviyesi | 🔴 Kritik |
| Walk-forward report (HTML/PDF) | ⚠️ Temel | ✅ QuantConnect seviyesi | 🟠 Yüksek |
| Monte Carlo simülasyonu | ❌ Yok | ✅ QuantConnect seviyesi | 🟠 Yüksek |
| Parameter optimization (Grid/Random/Bayesian) | ❌ Sadece grid | ✅ Optuna seviyesi | 🟠 Yüksek |
| Live paper trading (Broker connected) | ❌ Sadece simülasyon | ✅ TradingView/IBKR seviyesi | 🔴 Kritik |
| Strategy marketplace | ❌ Yok | ✅ TradingView seviyesi | 🟢 Orta |

### 4. 👥 **Sosyal ve Eğitim** ❌ **EKSİK**
| Özellik | Mevcut | Gerekli | Öncelik |
|---------|--------|---------|---------|
| Copy trading / Signal following | ❌ Yok | ✅ eToro/NAGA seviyesi | 🟢 Orta |
| Community chat / Idea stream | ❌ Yok | ✅ TradingView/eToro | 🟢 Orta |
| Eğitim modülü (Kurs, Quiz) | ❌ Yok | ✅ Investopedia/StockYatra | 🟢 Orta |
| Leaderboard / Turnuva | ❌ Yok | ✅ StockYatra/Webull | 🟢 Orta |
| Mentor/Coach sistemi | ❌ Yok | ✅ SouqView | 🟢 Orta |

### 5. 📱 **Mobil/Platform Özellikleri** ⚠️ **KISMİ**
| Özellik | Mevcut | Gerekli | Öncelik |
|---------|--------|---------|---------|
| Push notification (Fiyat, Alarm, Haber) | ⚠️ Sadece FCM temel | ✅ Tüm platformlar | 🔴 Kritik |
| Widget (Android/iOS) | ❌ Yok | ✅ Webull/Trading212 | 🟠 Yüksek |
| Wear OS / watchOS | ❌ Yok | ✅ Webull/Trading212 | 🟢 Orta |
| Tablet optimized UI | ❌ Sadece phone | ✅ TradingView/moomoo | 🟠 Yüksek |
| Desktop app (Native, not WebView) | ❌ WebView | ✅ TradingView/TC2000 | 🟠 Yüksek |
| Offline mode (Cached data) | ⚠️ Sadece cache | ✅ Tradicted | 🟢 Orta |
| Biometric login | ❌ Yok | ✅ Webull/Trading212 | 🟢 Orta |
| Dark mode with custom palette | ⚠️ Temel | ✅ TradingView | 🟢 Orta |

### 5. 🏛️ **Altyapı ve Güvenlik** ⚠️ **KISMİ**
| Özellik | Mevcut | Gerekli | Öncelik |
|---------|--------|---------|---------|
| Encrypted local database (SQLCipher) | ❌ Plain SQLite | ✅ SQLCipher | 🔴 Kritik |
| Audit log (Immutable) | ✅ JSONL | ✅ Immutable | ✅ Tamam |
| 2FA / TOTP | ❌ Yok | ✅ Tüm brokerler | 🔴 Kritik |
| Role-based access (Admin/Viewer) | ❌ Tek kullanıcı | ✅ QuantConnect teams | 🟢 Orta |
| API rate limiting / DDoS koruması | ❌ Yok | ✅ Cloudflare/AWS | 🟢 Orta |
| Automated backup (S3/GCS) | ❌ Yok | ✅ Günlük yedek | 🟢 Orta |

### 6. 🇹🇷 **BIST'e Özel Eksikler** 🔴 **KRİTİK**
| Özellik | Mevcut | Gerekli | Öncelik |
|---------|--------|---------|---------|
| Gerçek BIST Level-2 / Tezel verisi | ❌ Sadece kapanış | ✅ Foreks/Investing.com | 🔴 Kritik |
| KAP haber/duyuru beslemesi | ❌ Yok | ✅ KAP API / Investing.com | 🔴 Kritik |
| VIOP (Vadeli İşlem) verisi | ❌ Yok | ✅ Foreks/İnvesting | 🟠 Yüksek |
| Serbest piyasa döviz (Dolar/Euro) | ❌ Sadece TCMB | ✅ Foreks/Investing | 🟠 Yüksek |
| Emtia (Altın, Petrol, Bakır) | ❌ Yok | ✅ Foreks/Investing | 🟢 Orta |
| Kripto Spot + Futures (Binance/Bybit) | ❌ Sadece spot | ✅ Binance/Bybit Demo | 🟠 Yüksek |
| US Premarket/After-hours | ❌ Yok | ✅ Webull/moomoo | 🟢 Orta |

---

## 📋 **İyileştirme Planı (3 Aşamalı)**

### **FASE 1: Temel Altyapı ve Veri (Hafta 1-4)** 🔴 **KRİTİK**
```
Hafta 1-2: Veri Altyapısı
├── ✅ In-memory SQLite → Production SQLite (WAL mode)
├── ✅ TA-Lib kurulumu ve indicator engine
├── ✅ Binance WebSocket (real-time crypto)
├── ✅ TwelveData / AlphaVantage Forex API entegrasyonu
├── ✅ TEFAS/KAP BIST veri beslemesi
└── ✅ Redis cache layer (fiyat cache)

Hafta 3-4: Sinyal Motoru ve Portfolio
├── ✅ Signal Engine ile veri entegrasyonu
├── ✅ Portfolio execute_signal() gerçek veriyle
├── ✅ Walk-forward optimization (DSR/PBO/OOS) çalışır hale
├── ✅ Database seed/initialize scriptleri
└── ✅ Systemd/NSSM servis konfigürasyonu
```

### **FASE 2: Üretim Kalitesi (Hafta 5-10)** 🟠 **YÜKSEK**
```
Hafta 5-6: Grafik ve Teknik Analiz
├── fl_chart ile multi-timeframe (5m/15m/1h/4m) çizimi
├── TA-Lib wrapper: EMA, RSI, BB, MACD, ATR, ADX (min 20)
├── Çizim araçları: Trend, Fibonacci, Pitchfork
├── Chart replay: Bar-by-bar playback, hız kontrolü
└── Visual strategy builder (Drag-drop → Pine Script/Python)

Hafta 7-8: Alarm ve Bildirim Sistemi
├── Fiyat + İndikatör koşullu alarm
├── Local notification (Flutter)
├── FCM Push notification (Firebase)
├── Background fetch / Background fetch

Hafta 9-10: Backtest UI ve Raporu
├── Walk-forward sonuçları görselleştirme (DSR/PBO grafikleri)
├── HTML/PDF rapor export
├── Monte Carlo simülasyonu entegrasyonu
├── Parameter optimization UI (Grid/Random/Bayesian)

Hafta 11-12: Test ve Release
├── Unit test %80+, Integration test
├── Load testing (1000 concurrent users)
├── flutter build apk/appbundle, Windows installer
├── Play Store / GitHub Releases automation
```

### **FASE 3: Fark Yaratan Özellikler (Hafta 11-20)** 🟢 **ORTA**
| Özellik | Süre | Açıklama |
|---------|------|----------|
| **Visual Strategy Builder** | 4-6 hafta | Drag-drop bloklar (Entry/Exit/Filter/Sizing) → Pine Script/Python kod üretir |
| **Chart Replay** | 3-4 hafta | Tarihsel veriyi bar-bar oynatma, hız kontrolü, pozisyon simülasyonu |
| **Options/Vadeli Analiz** | 4-6 hafta | Greeks, IV surface, risk graph, spread stratejileri |
| **Copy Trading / Signal Marketplace** | 4-6 hafta | Kullanıcı stratejilerini paylaşır, başkaları abone olur (paper-only) |
| **Multi-account / Team** | 2-3 hafta | Rol tabanlı erişim, shared portfolio, mentor modu |
| **Vergi Raporu (TR)** | 2-3 hafta | Matrah, stopaj, GVKY raporu (GIB formatında) |
| **Desktop Native (Tauri/Electron)** | 3-4 hafta | WebView yerine native Rust/Go frontend |
| **Vergi Raporu (TR)** | 2-3 hafta | Matrah, stopaj, GVKY raporu (GIB formatında) |

---

## 📊 **ÖZET SKOR TABLOSU**

| Kategori | Mevcut | Hedef | Boşluk |
|----------|--------|-------|--------|
| **Veri Beslemesi** | 30% (stub) | 90% | 🔴 |
| **Sinyal Motoru** | 40% (işletimsiz) | 85% | 🔴 |
| **Portföy/Risk** | 70% | 90% | 🟡 |
| **Optimizasyon** | 30% (verisiz) | 80% | 🔴 |
| **Experiment/Evidence** | 85% | 95% | 🟢 |
| **Mobile UI/UX** | 80% | 90% | 🟢 |
| **Grafik/TA** | 10% (sadece bar) | 70% | 🔴 |
| **Alarm/Bildirim** | 0% | 80% | 🔴 |
| **Backtest/UI** | 20% | 75% | 🔴 |
| **Altyapı/DevOps** | 40% | 85% | 🔴 |
| **Güvenlik/Compliance** | 60% | 90% | 🟡 |

**Genel Tamamlanma: ~45%**

---

## 🚀 **İLK YAPILACAK 5 İŞ (Bugün Başlanacak)**

1. **`backend/app/services/data_feeds.py`** → `TEFASFeed.fetch_symbol()` gerçek API çağrısı yaz
2. **`backend/app/services/data_feeds.py`** → `BinanceFeed.start_ws()` WebSocket loop + reconnect yaz
3. **`backend/start.ps1`** → `config.local.yaml` örneği oluştur, `.env` şablonu ver
4. **`backend/app/main.py`** → `/health/panel` endpoint'ini test et (mock data ile)
5. **`app/android/app/src/main/kotlin/.../MainActivity.kt`** → `SmsHandoff` MethodChannel implement et

---

## 🎯 **BAŞARI KRİTERLERİ (Definition of Done)**

| Kategori | Kriter |
|----------|--------|
| **Backend API** | 30+ endpoint 200 OK, <200ms p95 |
| **WebSocket** | Bağlantı kesintisiz 1 saat, auto-reconnect |
| **Veri Tazeliği** | <5 saniye gecikme, %99.9 uptime |
| **Mobil Uygulama** | APK build success, Flutter analyze clean |
| **Test Coverage** | Backend >80%, Mobile >70% |
| **Dokümantasyon** | Swagger/OpenAPI, README, CHANGELOG güncel |

---

## 📅 **TAKVİM (20 Hafta = ~5 Ay)**

| Hafta | Odak | Teslimatlar |
|-------|------|-------------|
| 1-2 | Veri + Sinyal | Çalışan veri beslemesi + sinyal motoru |
| 3-4 | Portföy + Risk | Paper trading + risk metrikleri |
| 5-6 | Grafik + İndikatörler | 20+ TA indikatörü, multi-timeframe chart |
| 7-8 | Alarm + Bildirim | FCM push, local notif, conditional alarm |
| 9-10 | Backtest UI | Walk-forward raporları, DSR/PBO grafikleri |
| 11-12 | Push/FCM | Firebase Cloud Messaging |
| 13-14 | Visual Strategy Builder | Drag-drop → Pine Script/Python |
| 13-14 | Chart Replay | Bar-by-bar playback, speed control |
| 15-16 | Options/Vadeli | Greeks, IV surface, risk graph |
| 17-18 | Copy Trading / Marketplace | Signal sharing, paper-only |
| 19-20 | Multi-account / Tax Report | Team, TR vergi raporu, Desktop native |

---

## 🎯 **İLK YAPILACAK 5 İŞ (Bugün)**

1. **`backend/app/services/data_feeds.py`** → `TEFASFeed.fetch_symbol()` gerçek API çağrısı yaz
2. **`backend/app/services/data_feeds.py`** → `BinanceFeed.start_ws()` WebSocket loop + reconnect yaz
3. **`backend/start.ps1`** → `config.local.yaml` örneği oluştur, `.env` şablonu ver
4. **`backend/app/main.py`** → `/health/panel` endpoint'ini test et (mock data ile)
5. **`app/android/app/src/main/kotlin/.../MainActivity.kt`** → `SmsHandoff` MethodChannel implement et

---

**Bu plan tamamen uygulanabilir, test edilebilir ve ölçülebilir kriterlere sahiptir. Her hafta sonunda "Definition of Done" kontrolü ile ilerleme takip edilebilir.** 🚀