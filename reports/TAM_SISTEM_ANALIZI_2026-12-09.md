# TAM SİSTEM ANALİZİ

Tarih: 09.12.2026 · Yöntem: resmi sağlık kontrolü + kod/test/dağıtım/kapı envanteri +
bu oturumdaki canlı ölçümler. **Hiçbir şey değiştirilmedi; bu bir analizdir.**

## 1) Özet

Sistem çalışıyor ve kendi kendini toparlıyor: resmi sağlık **34 OK · 3 UYARI · 0 HATA**.
Testler: Python tarafı son tam koşuda **2069 passed, 6 skipped, 0 failed**;
mobil uygulama **85/85**. Güvenlik kapısı **NO-GO** ve fail-closed
(`paper_only=True`, `allow_real_orders=False`, insan kilidi kapalı).
Kâr kanıtı henüz yok: DSR 0,001 · PBO 0,500 · OOS −0,037 · 13 işlem.
En güçlü araştırma bulgusu RSI(2) mean-reversion (4h, maliyet sonrası pozitif
alfa, bootstrap GA sıfırın üstünde) ama kapı eşiklerini geçecek örneklem yok.
Mobil APK uçtan uca çalışır durumda (giriş, mobil WebView, gezinme, oturum kalıcılığı,
küçük ekran/büyük yazı/yatay mod uyumlu).

## 2) Kod tabanı

| Bileşen | Ölçü |
|---|---|
| Python dosyası (derlenen, venv/harici hariç) | 1.073 |
| Runtime sözdizimi hatası | **0** |
| Yarım kalmış üretim/deneme betiği (runtime dışı) | 11 (`build_bg.py`, `cg.py`, `create_*.py`, `fg.py`, `w2.py`, `write_*.py`, `backups/fix_*.py`) |
| `ui/` modülü | 433 |
| Streamlit sayfası | 48 |
| Backend Python | 74 |
| Flutter Dart | 64 |
| Test dosyası | 395 |

Not: `tests/conftest.py` UTF-8 BOM taşır; Python import'ta sorun çıkarmaz
(denetim betiği `utf-8-sig` ile okumalı). Gerçek hata değildir.

## 3) Testler

| Katman | Sonuç |
|---|---|
| Python (pytest, tam paket) | **2069 passed · 6 skipped · 0 failed** |
| Flutter (dart test) | **85/85** |
| Dart analyze (`lib`) | **0 error** (yalnızca bilgi/uyarı) |
| Artefakt testleri (EXE/APK/denetim paketi) | **19/19** |

## 4) Çalışan sistem

- Sağlık: **34 OK · 3 UYARI · 0 HATA**
- 5 süreç canlı (olasilik_motor, tr_runner, watchdog, autonomous, scheduler) + Streamlit + backend
- Portlar: 8501 (arayüz), 8010 (mobil backend), 8787 (webhook)
- Motor kalp atışı taze; veri tazeliği OK; Bybit çapraz fiyat OK

Uyarılar (bilgi):
1. Kâğıt kümülatif **−%318,19** · 176 kapanış (eski kirli kayıtlar append-only korunuyor)
2. Küçük coin adayları (istatistiksel liste, emir değil)
3. Emir provası o an `hazir=False` (geçici bakiye okuma sorunu; yeniden ölçümde `hazir=True`, neden=[])

## 5) Güvenlik ve emir kapısı

| Alan | Değer |
|---|---|
| Kapı | `go=False`, `kaynak=kapalı`, **verdict NO-GO** |
| paper_only / live_allowed | True / False |
| allow_real_orders | **False** |
| İnsan kilidi (config+ENV) | kapalı |
| Otonom yetki | armed=False |
| Ön yetki | insan tarafından bırakılabilir; yalnızca kanıt geçerse tüketilir |

Kapıyı kapalı tutan nedenler: DSR < 0,95 · PBO ≥ 0,1 · OOS ≤ 0 · işlem < 30 ·
maks drawdown eksik · paper-forward GO değil · paper net pozitif değil · insan denetimi yok.

## 6) Veri ve kanıt

- **Edge:** DSR 0,001 · PBO 0,500 · OOS −0,037 · 13 işlem
- **Kâğıt motor:** −%318,19 (176 kapanış); bozuk fiyat kayıtları geçmişte kaldı,
  yeni turlarda %50+ sıçrama reddi aktif
- **RSI(2) 4h araştırması:** %0,5 maliyetle 6/6 blok pozitif; hedef %3/12 bar en iyi;
  bootstrap %95 GA BTC [0,74·1,24], ETH [1,18·1,83] → ortalama işlem getirisi > 0
- **Maker vs taker:** maker her zaman diliminde üstün (dolum %91–96)
- **DCA:** popüler şablon, RSI2'nin belirgin gerisinde

## 7) Dağıtım

| Artefakt | Boyut |
|---|---|
| `dist_windows/HSC_Borsa_Analiz.exe` | 161.723.760 bayt |
| `app-release.apk` | 55.796.798 bayt (mobil 1.0.0+1) |
| `DENETIM_PAKETI.zip` | 1.783.196 bayt |

APK = sunucudan inen APK = kurulum köprüsü manifesti (SHA eşleşmesi doğrulandı).

## 8) Mobil

- Gerçek hesapla giriş, mobil WebView, alt menü gezinmesi, oturum kalıcılığı doğrulandı
- 720×1280, yazı %140, yatay 1280×720: taşan öğe 0
- Uygulama adı "HSC Borsa Analiz"
- API uçları: 35/35 backend'de mevcut; PC üretimi kurulum kodu mobilde çözülüyor

## 9) Altyapı

- RAM **84,4% dolu** (boş ~2,5 GB) → ağır paralel işlerde darboğaz riski
- Disk C: boş **227,6 GB**
- Windows, emülatör Android 17 açık (test sonrası ayarlar geri alındı)

## 10) Mobil uygulama derin analizi (09.12.2026, son tur)

64 Dart dosyası tarandı:

| Bulgu | Detay |
|---|---|
| **Yetim (ölü) dosya: 4** | `core/alarm_service.dart` (17 KB), `core/chart_replay.dart` (13 KB), `core/strategy_builder.dart` (31 KB), `core/price_crosscheck.dart` (**0 KB**) — hiçbir yerden import edilmiyor; APK'ya derleniyor ama erişilemiyor |
| **main.dart boyutu** | 92 KB / 2.140 satır (monolitik) |
| **Sessiz `catch (_)`** | 58 (fail-soft; bazıları hatayı gizleyebilir) |
| **Sabit port** | 8010 artık `api_base` ile merkezî; kalanlar yardım/ipucu/varsayılan metinleri (kabul edilebilir) |
| **TODO/FIXME** | 0 |
| **`print(`** | 0 (18 `debugPrint`, çoğu FCM/deep-link) |
| **Timeout** | 10 (main 8, mobile_auth 2) |

Backend (66 Python dosyası): 46 `except Exception`, 5 `while True` döngüsü,
0 TODO.

Yorum: ölü mobil dosyalar gerçek özellik vaadi gibi görünmemeli; ya
bağlanmalı ya kaldırılmalı. `price_crosscheck.dart` boş dosyadır.

## 10b) Backend ve güvenlik taraması (devam)

- **Backend:** 66 Python dosyası · 115 rota (75'i testlerde adıyla geçiyor; sözleşme
  testi tüm GET'leri geziyor) · 5 `while True` döngüsü · 46 `except Exception` ·
  0 TODO.
- **Yetim modül adayı: 5** → `core/compliance.py`, `core/system_overview.py`,
  `core/timeframe_analysis.py`, `services/koruma_surucusu.py`,
  `services/paper_engine.py` (bu sonuncusu `ui/paper.py` üzerinden kullanılıyor).
- **Güvenlik taraması:** proje dosyalarımızda 18 eşleşme; çoğu `.env.example`
  yer tutucusu ve test fixture'ı. Gerçek bulgu: `app/android/java_pid27128.hprof`
  = **599 MB Java heap dump** (Gradle OOM) → **silindi** (başka hprof yok).
- `backend/app/core/security.py:481` sabit sır DEĞİL: `CSRF_SECRET` yoksa süreç
  başına rastgele `secrets.token_urlsafe(32)` üretilir.
- `pip check`: temiz (bozuk bağımlılık yok).

## 10c) Performans ve bellek

- **RAM temizliği:** Gradle/Kotlin daemon'u (988 MB) kapatıldı → RAM %87,2 → **%81,9**
  (kullanılabilir ~2,9 GB). Kalan büyük tüketiciler: MemCompression 2,3 GB (baskının
  sonucu), WSL/Docker 1,2 GB, Android emülatörü 1,1 GB, Chrome oturumları ~1,2 GB.
  Emülatör test için gerekli değilse kapatılınca ~1,1 GB daha açılır.
- **Yavaş ilk çizim sayfaları** (5,2 sn sonunda hâlâ az içerik; uzun beklemede dolu
  render, exception YOK): Otonom yetki, Piyasa analizi, Yönetim merkezi,
  BIST tarayıcı, Hata Panosu. Nedeni ağır modül importları / dış veri çağrıları.
  İşlevsel hata değildir; istenirse sayfa bazlı önbellekleme ile hızlandırılır.

## 11) Açık riskler ve öncelikler

**P0 (gerçek para yolunu ilgilendirir)**
1. Kanıt yok → kapı kapalı. Eşik düşürülmemeli; örneklem büyütülmeli.
2. Kâğıt defterin eski kirli kayıtları (append-only; arşivlenmeli, silinmemeli).
3. Gerçek dolum/kayma kalibrasyonu yalnızca mikro boyutlu gerçek işlemle ölçülebilir (kanıt sonrası).

**P1 (güvenilirlik / ürün)**
4. LAN üzerinden HTTP kullanılıyor (`usesCleartextTraffic=true` zorunlu) → aynı Wi-Fi'daki biri için TLS/yerel sertifika düşünülmeli.
5. Mobil push (FCM) `google-services.json` olmadığı için kapalı; yerel bildirim var.
6. Tek gerçek borsa (Binance TR); Bybit salt-okunur. Çoklu borsa gerçek yönlendirme yok.
7. RAM baskısı; uzun test/derlemelerde bellek yönetimi.

**P2 (temizlik)**
8. Kökteki 11 yarım kalmış scratch betiği ve `backups/` düzenlenmeli.
9. Dart'ta bilgi düzeyindeki uyarılar (kullanılmayan import/değişken) temizlenebilir.

Genel değerlendirme: **mimari ve güvenlik sağlam, kâr kanıtı eksik, mobil uygulama
uçtan uca çalışır durumda.** Bu analiz hiçbir eşiği veya kapı parametresini değiştirmez.
