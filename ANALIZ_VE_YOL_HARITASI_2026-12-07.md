# HSC Borsa Analiz — Derin İnceleme ve Yol Haritası

**Tarih:** 7 Aralık 2026
**Kapsam:** `C:\Users\hakan\OneDrive\Desktop\al sat boto` (salt okuma incelemesi)
**Yöntem:** Kaynak kod okuma (satır bazlı), dosya/dizin envanteri, statik metrikler, git durumu, mevcut ekran görüntüleri, web araştırması.
**Kısıtlar:** Kod çalıştırılmadı, hiçbir emir/istek gönderilmedi, `users/` altındaki sır dosyalarının içeriği okunmadı, hiçbir dosya değiştirilmedi/silinmedi. Bu rapor yeni bir dosyadır; mevcut `ANALIZ_VE_YOL_HARITASI.md` dosyasına dokunulmadı.

> **Önemli uyarı:** Bu incelemede testler **çalıştırılmadı** (proje `users/` altında canlı durum yazıyor; salt-okuma kuralı gereği). Aşağıdaki "test var" ifadeleri dosya/örnek sayımına dayanır, "testler geçiyor" anlamına gelmez. Aynı şekilde Streamlit arayüzü ve Flutter uygulaması **açılıp görülmedi**; UI değerlendirmesi kod okuması + mevcut görseller üzerindendir.

---

## 0. Yönetici özeti — en kritik 5 iş

| # | İş | Neden ilk sırada | Tahmin |
|---|---|---|---|
| 1 | **`edge_status()` içindeki eşik-bypass'ını kaldır** (`ui/order_gate.py`) | "Kanıta bağlı" gerçek emir kapısı, dosyada 3 alan `true` yazılınca DSR/PBO/OOS/maxDD testlerini tamamen atlıyor. Tek dosya düzenlemesi = gerçek para yolu. | 1-2 gün |
| 2 | **Gerçek emir yolunu fiilen imkânsız hale getir** (paper-only'yi kodla kilitle, `HSC_ALLOW_REAL_ORDERS` yolunu devre dışı bırak) | İnsan kilidi + otonom kilit + tek emirlik kota = üç ayrı açma yolu var; hepsi dosya/ortam değişkeniyle erişilebilir. Tek bir yol kalmalı. | 2-3 gün |
| 3 | **Backend ↔ Streamlit çift gerçeğini tekilleştir** (FastAPI katmanı pratikte kullanılmıyor) | 978 satırlık `backend/app/main.py`, TimescaleDB/Redis/Docker yığını var; Streamlit hâlâ `users/*.json` okuyor. Çift bakım + çift doğruluk kaynağı. | 3-5 gün (karar + ilk dilim) |
| 4 | **UI'yi 45 sayfadan 10-12 anlamlı ekrana indir** | 45 sayfa / 10.6k satır sayfa kodu, 408 UI modülü; menü kalabalığı, tekrar eden paneller, sabit metinli "DURAKLAT" banner'ı (`app_pages/ana_panel.py:22`). | 5-8 gün |
| 5 | **Kod tabanını temizle: 50 referanssız `ui/` modülü, 1761 değişik kalan dosya, kökteki tek seferlik scriptler** | Değişiklik riski ve regresyon maliyeti buradan geliyor; CI'nin ölçtüğü şey ile gerçek ürün ayrışmış durumda. | 3-4 gün |

---

## 1. Proje envanteri (ölçülen)

| Metrik | Değer | Not |
|---|---|---|
| Proje kökü Python dosyası | **1.169** | vendor (`firecrawl-main`, `Deep-Research-skills-master`) hariç |
| `ui/` | **408 modül, 57.939 satır** | 409 dosyadan `__init__` hariç |
| `app_pages/` | **45 sayfa, 10.633 satır** | en büyüğü `kar_merkezi.py` 86.847 bayt / 1.546 satır |
| `streamlit_app.py` | 744 satır, **45 `st.Page(...)`** | menüye kayıtlı sayfa sayısı |
| `backend/app` | 62 dosya; `main.py` 978 satır | `api/` ve `models/` dizinleri **boş** |
| `borsa_bot/` | 16 modül, ~2.4k satır | en büyüğü `backtest.py` 773, `binance_tr.py` 535 |
| Flutter `app/lib` | **61 `.dart`, 8.652 satır** | `main.dart` tek başına 1.831 satır |
| Testler | **357 `test_*.py`, ~1.624 test fonksiyonu** | ayrıca `app/test` altında 51 Dart testi |
| Git durumu | **1.761 değişik dosya, 119 izlenmeyen**, son diff +7.806/−4.128 | son commit `644672d` (4 Aralık 2026) |
| TODO/FIXME | **8** (tüm Python + Dart) | sayı düşük; sorun TODO değil, kapsam |

Sayıların kendisi bir bulgu: **57 binden fazla satır `ui/` kodu, 10 bin satır sayfa kodu** ve bunun karşısında tek bir kullanıcı akışı (panel → sinyal → paper portföy). Kod hacmi ile ürün yüzeyi orantısız.

---

## 2. Mimari ve gerçek çalışma akışı

### 2.1 Katmanlar

```
[Windows başlangıç]  Startup\HSC_Bot_Start.bat
        └─ launch_all.py ──┬─ ui.watchdog_runner      (süreç gözetimi)
                          ├─ ui.tr_runner            (analiz/cycle motoru)
                          ├─ ui.autonomous_scheduler (saatlik/günlük görevler)
                          ├─ ui.autonomous           (yönetici karar analizi)
                          ├─ ui.olasilik_motor       (paper olasılık motoru)
                          └─ launch_app.py → streamlit.exe run streamlit_app.py (port 8501)

[CLI]      main.py  scan | backtest | chart  →  borsa_bot/
[Arayüz]   streamlit_app.py (giriş kapısı) → app_pages/*.py (45 sayfa) → ui/*.py (408 modül)
[Paralel]  backend/app/main.py (FastAPI, 54 route + 1 WS) → services/ → SQLAlchemy/TimescaleDB
[Mobil]    Flutter app/lib → WebSocket → (backend veya Streamlit köprüsü)
```

### 2.2 Giriş noktaları

- **`launch_all.py`** — "Exactly-One" başlatma iddiası belgelenmiş; `_kill_old_runners()` ile eski kopyaları kapatıyor, sonra 5 modülü `.venv` ile `-m` olarak ayrı süreçte başlatıyor, sonra `launch_app.main()`. Süreç yönetimi `psutil` ile, log `users/autostart.log`. **Değerlendirme:** bu dosya projenin en disiplinli parçası; tek sorun, başlattığı 5 sürecin her birinin kendi durum dosyalarını yazması (kaynak çakışması riski).
- **`launch_app.py`** — Streamlit'i başlatır; ayrıca "ghost" global `streamlit.exe`/`dashboard.py` süreçlerini öldürüyor. `_kis_yanlis_surecleri()` gibi savunmalar, ortamın zamanla kirlendiğinin kanıtı.
- **`main.py`** — temiz CLI: `scan`, `backtest`, `chart`. `borsa_bot` katmanının gerçek ve çalışan girişi. Kod kalitesi burada en yüksek.
- **`streamlit_app.py`** — 744 satır: `st.set_page_config`, mobil menü, `_safety()` banner, oturum geri yükleme (`ui/session_persistence`), e-posta/parola girişi (`_render_auth()`), **"Misafir olarak devam"** (satır ~225, `guest_read_only`), sonra 45 `st.Page`.
- **`backend/app/main.py`** — 978 satır, **54 REST route + 1 WebSocket** (`/ws/seq`, satır 117). Ancak `backend/app/api/` **boş**; tüm endpoint'ler tek dosyada. Servisler `services/` altında (signal_engine, data_feeds, portfolio, optimization, experiment, alarm, install_bridge).

### 2.3 Tek doğruluk kaynağı sorunu (en yapısal bulgu)

Streamlit uygulaması ile FastAPI backend **aynı işlevlerin iki ayrı uygulaması**:

| İşlev | Streamlit tarafı | Backend tarafı |
|---|---|---|
| Sinyal motoru | `borsa_bot/signals.py` + `ui/*strateji*` | `backend/app/services/signal_engine.py` (23.5 KB) |
| Portföy | `ui/portfolio.py` | `backend/app/services/portfolio.py` (20.7 KB) |
| Veri akışı | `ui/live_feed.py`, `ui/ws_feed.py`, `borsapy`/`yfinance` | `backend/app/services/data_feeds.py` (TEFAS, Binance WS, TwelveData) |
| Kalıcılık | `users/*.json`, `*.jsonl` | SQLAlchemy + **TimescaleDB**, 17 tablo |
| Alarm | `ui/price_alerts.py`, `ui/watch_alerts.py` | `backend/app/services/alarm_service.py` |

Streamlit tarafı backend'i yalnızca **3 yerde** kullanıyor: `app_pages/kar_merkezi.py:130`, `:729`, `:811` (`backend.app.core.report_text / perf_dashboard / export`). Yani Docker Compose'daki `api`, `timescaledb`, `redis`, `worker` servisleri pratikte ürünün çalışması için gerekli değil. Bu, "hangi sistemi geliştiriyoruz" sorusunun cevapsız kaldığı anlamına gelir.

**Ölçülen sonuç:** `docker-compose.yml` 5 servis (api, streamlit, timescaledb, redis, worker) tanımlıyor; `worker` komutu `sleep infinity`. Redis yalnızca `core/lock.py` ve `db/connections.py` içinde referanslı.

### 2.4 `borsa_bot/` katmanı

**Sinyal üretimi — `borsa_bot/signals.py` (236 satır).**
Ağırlıklı puanlama: RSI (1.5), MACD (1.5), Trend/SMA dizilimi (1.0), Bollinger %B (1.0), Stokastik (1.0), OBV (0.5), VWAP (0.5). `max_abs_score()` ile gerçek maksimum katkı hesaplanıp ±5'e normalize ediliyor, eşikler `strong_buy 4 / buy 2 / sell −2 / strong_sell −4`. Bu tasarım doğru: **backtest ve canlı aynı `score_to_signal()` fonksiyonunu kullanıyor** — iki katman arasında eşik kayması olmuyor.

İki somut kusur:
1. **Ölü ifadeler:** MACD bloğunun başında `float(last.get("MACD", 0)) if pd.notna(...) else 0.0` (satır ~40-41) ve Trend bloğunda `SMA_50`/`SMA_200` için aynısı — hesaplanıp atılıyor. Niyet muhtemelen "değişken tanımla"; kod hiçbir şey yapmıyor. Zararsız ama kafa karıştırıcı.
2. **OBV yorumu** ("Hacim artisli yelis -> Onay", satır ~117) yazım hatası; ayrıca OBV_Falling geriye dönük uyumluluk dalı (`"OBV_Falling" in last.index`) iki davranışı aynı fonksiyonda tutuyor — teknik borç.

**Risk — `borsa_bot/risk.py` (79 satır).** `position_size()` risk-bazlı (sermaye × risk% / stop mesafesi) + "alım gücü kilidi" (`qty*entry <= capital`). `fixed_fraction_size()` leverage'ı reddediyor (fraction ∉ (0,1] → 0). `stop_levels()` long/short. **Doğru ve sade.** Eksik: korelasyon/portföy ısı limiti, sektör yoğunlaşması, likidite filtresi.

**Guard'lar — `borsa_bot/guards.py` (135 satır).** Freqtrade `protections` esinli: cooldown, stoploss lookback/limit/pause, günlük zarar tavanı, drawdown kademeleri (%3 → %50 boyut, %5 → %25, %8 → dur), minimum işlem aralığı. **Bu, projenin en iyi yazılmış risk parçası**: saf state, ağ yok, test edilebilir.

**Backtest — `borsa_bot/backtest.py` (773 satır).** Event-loop, komisyon/slippage, equity eğrisi, CAGR/maxDD/win-rate; `guards` ile entegre. Metodolojik eksikler: walk-forward/purged CV arayüzü yok (bunlar `ui/purged_cv.py` ve `ui/purged_validation.py`'de ayrı yaşıyor ama **ikisi de referanssız** — aşağıya bak), çoklu sembol portföy backtest'i tek sembol odaklı.

**Borsa adaptörleri.**
- `borsa_bot/exchange_base.py` (503 satır): Order/OrderResult/Trade/Kline/Balance tipleri, `ExchangeError` hiyerarşisi (Auth, RateLimit, InsufficientBalance, InvalidOrder, Unavailable), `ExchangeRegistry`. **Olgun bir soyutlama.**
- `borsa_bot/exchanges/binance_tr.py` (535 satır): REST (`urllib`), saat-ofseti senkronu, kline/ticker/depth/order. `place_order()` → `ui.order_gateway.send_payload()` (satır 430). Yani **kapı zinciri burada da uygulanıyor** — iyi.
- `binance_global.py` (46 satır): iskelet düzeyinde, futures yöntemleri `create_binance_global.py` adlı kök script ile üretilmiş (kod üretimi izleri dosyada duruyor).

**Emir yaşam döngüsü (fiili zincir):**

```
strateji/otonom karar
  └─ ui/tr_scalper.py:_order()  (satır 405)  veya sell() (satır 681)
        ├─ order_gate.guard("POST", "/open/v1/orders")      ← merkezi kapı
        │     ├─ kill-switch / HALT dosyası?         → RED
        │     ├─ tek-emirlik HMAC token (consent_guard)? → doğrula+tüket
        │     ├─ allow_real_orders()? (config + ENV veya otonom) → RED/GEÇ
        │     └─ edge_gate()? (kanıt)                → RED/GEÇ
        ├─ order_guard.allow_order()                         ← ikinci fren
        ├─ symbol filtreleri (step/tick/minNotional)         ← toz koruması
        └─ order_gateway.submit() → P0 limits/sembol izni → HTTP
```

Bu zincir **iyi düşünülmüş**; sorun zincirin halkalarında değil, halkalardan birinin (edge gate) kendi içinde bir bypass taşımasında.

---

## 3. Güvenlik ve canlıya çıkış riskleri (para kaybı senaryoları)

### R1 — Edge kanıtında "eşik muafiyeti" (kritik)

`ui/order_gate.py → edge_status()` içinde şu blok var:

```python
if data and data.get("go") is True and data.get("human_audit_ok") is True \
        and not data.get("failed_criteria") and data.get("paper_go") is True:
    # "Gerçek P&L kanıtı — istatistiksel eşikler esnetilir."
    return {"go": True, ...}
```

Yani `users/edge_verdict.json` içine **dört alan** yazıldığında (`go`, `human_audit_ok`, `paper_go` = true, `failed_criteria` = boş) DSR ≥ 0.95, PBO < 0.10, OOS net beklenti > 0, işlem ≥ 30, maxDD ≤ %20 kontrolleri **hiç çalışmıyor**. Dosya kullanıcı tarafından düzenlenebilen düz JSON. `paper_forward`/`edge_senkron` modülleri bu dosyayı yazıyor; tek bir hatalı senkron veya elle düzenleme gerçek alım kapısını açar.

Kodun kendi yorumu bunu itiraf ediyor: *"KULLANICI TALİMATI: sermayeyi büyüt, onay alma"*. Yorum, kararın gerekçesini gösteriyor ama riski ortadan kaldırmıyor. **Bu, projenin en yüksek öncelikli güvenlik açığıdır.**

### R2 — Gerçek emir için üç bağımsız açma yolu

`allow_real_orders()` şu üçünden biriyle `True` oluyor:
1. `config.yaml: security.allow_real_orders` **ve** `HSC_ALLOW_REAL_ORDERS=YES`,
2. `users/otonom_yetki.json` → `otonom_armed()` (armed + verdict GO + süre + edge SHA256 + makine denetimi),
3. `arm_user_order()` → tek emirlik HMAC token (15 dk TTL).

İkinci yol **insan tıklaması gerektirmiyor**: `ui/otonom_yetki.py → _ac()` yetkiyi kendisi açıyor ve ardından `ui/kullanici_emir.py → arm_auto()` ile alım kotasını da **kendisi** açıyor. Yani "insan onayı yok" tasarımı bilinçli; fakat sonuç şu: **daemon süreçleri (launch_all ile açılan 5 arka plan görevi) kanıt koşulları sağlandığında gerçek alım yapabilir ve bunu yapan tek bir insan eylemi yoktur.** Buna R1 eklenince kanıt koşulu da yumuşuyor.

### R3 — Süreç-global tek emir durumu

`ui/order_gate.py` içinde `_USER_ORDER` **modül düzeyinde global dict**. Streamlit tek süreçte çok oturum çalıştırır; iki kullanıcı aynı anda onaylarsa ikinci onay birincinin token'ını ezer (`_USER_ORDER = {...}`). Tek kullanıcılı masaüstü kullanımında pratikte sorun değil, "misafir" ve çok kullanıcılı senaryoda onay karışması riski var. Aynı şekilde `consent_used.json` tek dosya.

### R4 — Sırların saklanması

| Varlık | Yer | Değerlendirme |
|---|---|---|
| Kullanıcı parolaları | `users/accounts.json` (PBKDF2-HMAC-SHA256, 240k iterasyon, rastgele tuz) | **Doğru** (`ui/auth.py`) |
| Parolaların **geri çözülebilir** kopyası | `ui/sifre_kasasi.py` ("yönetici kasası") | Yüksek risk: şifreleme anahtarı (`users/admin_master.key`) aynı makinede; anahtar sızarsa tüm parolalar açılır. Şifre kurtarma ihtiyacı yoksa kaldırılmalı. |
| Onay HMAC anahtarı | `users/consent_secret` | Dosya sistemi erişimi olan herkes emir onayı üretebilir. |
| API anahtarları | `ui/api_keys.py`, `config.yaml` (`no_cloud_api_keys: true`) | Anahtar kullanımı UI'dan yönetiliyor; `.env.example` mevcut. İçerik okunmadı. |
| Çalışma zamanı bayrakları | `users/binance_tr_armed.json`, `binance_armed.json` | Dosya varlığı/yokluğu emir davranışını değiştiriyor — fail-closed tasarım iyi, ama dosya bütünlüğü korunmuyor (imza yok). |

`.gitignore` `users/` klasörünü dışlıyor (rapordaki `git status` çıktısında `users/` yok) — bu doğru karar. **Ancak** `users/` içindeki JSON'lar ürünün tek veri kaynağı; yedekleme `ui/backup_recovery` + `borsa_bot` dışı `disaster_recovery` ile yapılıyor, şifreleme yok.

### R5 — Rate limit ve hata yönetimi

- `backend/app/core/rate_limit.py` iyi tasarlanmış: `X-MBX-USED-WEIGHT` izlenir, %80'de yavaşla, %90'da dur, ayrı emir token bucket (10 sn'de 100). **Ancak bu modül `backend/` içinde; Streamlit emir yolu `ui/` üzerinden gidiyor.** `ui/` tarafında karşılığı `ui/order_gateway.py → limits()/filters()` ve `ui/fee_guard.py`. İki ayrı bütçe mantığı → tutarsızlık riski.
- Hata yönetimi: `ui/`'de yaygın `try/except Exception: pass` deseni. Tek başına sayılmadı ama `app_pages/ana_panel.py` gibi sayfalarda 3-4 ardışık sessiz yutma var; arıza "hiçbir şey görünmüyor" şeklinde tezahür eder. Otonom kapıda ise doğru desen kullanılmış (fail-closed + `except → ekle(..., False, ...)`).

### R6 — Kimlik doğrulama yüzeyi

Yerel parola + "misafir" (salt-okunur) + Android WebView için çerez tabanlı imzalı token (`ui/mobile_session`) + `users/browser_sessions.json`. Yerel tek makine için makul; **ama** `_render_auth` sonrası `guest` yolu ve `st.query_params["device"]` gibi parametrelerle davranış değişiyor. Mobil token'ın HttpOnly çerezle taşınması iyi bir karar.

**Özet risk tablosu**

| Risk | Olasılık | Etki | Not |
|---|---|---|---|
| R1 edge bypass ile gerçek alım | Orta | Çok yüksek | Tek dosya düzenlemesi yeterli |
| R2 otonom açma + daemon | Orta | Çok yüksek | Tasarım gereği insan yok |
| R3 global onay durumu | Düşük | Orta | Tek kullanıcıda düşük |
| R4 şifre kasası / HMAC anahtarı | Düşük | Yüksek | Aynı makinede anahtar |
| R5 iki ayrı rate-limit bütçesi | Orta | Orta | 418 IP ban riski |
| R6 misafir/mobil token yüzeyi | Düşük | Orta | Yerel kullanımda sınırlı |

---

## 4. Kod kalitesi sinyalleri

### 4.1 Ölü kod ve referanssız modüller

Basit referans taramasıyla (`import`/`from ui import`/`ui.<modül>`): **408 `ui/` modülünden 50'si hiçbir yerden çağrılmıyor (%12).** Bunların 20'den fazlası `meta_tasks_batch4..40` — yani otomatik/parti üretimi artefaktlar. Ayrıca:

- `ui/purged_cv.py`, `ui/purged_validation.py`, `ui/locked_holdout.py`, `ui/research_validation.py`, `ui/trend_edge_test.py` — **istatistiksel doğrulama modülleri referanssız.** Oysa sistemin "kanıta bağlı" iddiası tam olarak bu modüllere dayanmak zorunda. Yani en kritik metodoloji kodu, ürüne bağlı değil.
- `ui/trust_gate.py`, `ui/profit_engine.py`, `ui/price_alerts.py`, `ui/regime_strategy.py`, `ui/glossary.py`, `ui/live_bot.py`, `ui/kanit_biriktirme.py` vb. — referanssız.

Bu, "kod var ama ürün o kodu kullanmıyor" örüntüsünün ölçülebilir kanıtı.

### 4.2 Kopyala-yapıştır / çift tanım

- **`backend/app/services/signal_engine.py`: aynı dosyada iki kez tanımlı göstergeler** — `ema_indicator` satır 30 ve 127, `sma_indicator` 34/131, `rsi_indicator` 38/135, `bollinger_bands` 46/143, `macd_indicator` 54/151. Python'da ikinci tanım birinciyi ezer: **ilk blok tamamen ölü kod.** Ayrıca iki blok aynı göstergeleri farklı parametrelerle hesaplıyorsa sessiz davranış değişikliği riski var.
- Aynı işlev 3 yerde: sinyal motoru (`borsa_bot/signals.py`, `backend/.../signal_engine.py`, `ui/*strateji*`), portföy (`ui/portfolio.py`, `borsa_bot/portfolio.py`, `backend/.../portfolio.py`), `install_bridge` (`ui/`, `backend/`).
- `ui/` içinde "aynı fikrin N varyantı": `kar_odakli.py`, `kar_odakli_strateji.py`, `kar_politikasi.py`, `kar_planlamasi.py`, `kar_donus.py`, `profit_engine.py` — 6 modül, benzer amaç.

### 4.3 Dev dosyalar ve tek seferlik scriptler

- `app_pages/kar_merkezi.py`: 1.546 satır / 86 KB. `app_pages/bot_durumu.py`: 956 satır. `ui/tr_scalper.py`: 1.245, `ui/olasilik_motor.py`: 1.201, `ui/quick_profit.py`: 1.067, `ui/grid_research.py`: 902. Tek dosyada 1000+ satır = test edilemez birim.
- Kökte **39 `.py`** var; bunların büyük kısmı tek seferlik üretici/tamirci script: `w.py`, `w1.py`, `w2.py`, `write_bg.py`, `write_full.py`, `write_ci.py`, `write_binance_global.py`, `create_global.py`, `create_binance_global.py`, `fix_loc.py`, `fix_motor.py`, `fix_net.py`, `cg.py`, `fg.py`, `gen_ci.py`, `make_ci.py`, `bnb_test_raporu.py`… Bunlar üretim kodu değil; kod tabanının nasıl evrildiğinin izi.
- `ruff_output.txt` **3.9 MB**, `ruff_fix_output.txt` 662 KB, `mypy_output1..15.txt` — depoda 5 MB'ı aşkın araç çıktısı. `.gitignore`'a girmeli.
- `DENETIM_PAKETI/` + `.zip` (892 KB) + `build_exe/` + `dist_windows/` — paketleme artefaktları depo içinde.

### 4.4 Test ve CI

**Güçlü taraf.** 357 test dosyası, ~1.624 test fonksiyonu, `tests/conftest.py` içinde **autouse `offline_external_io`** fixture'ı (satır ~453) ağ çağrılarını `tests/offline_fakes.py` ile kapatıyor ve **tüm modül STATE yollarını `tmp_path`'e yönlendiriyor**. Bu, "testler canlı durumu bozmaz" garantisi açısından olgun bir yaklaşım.

Zayıf taraf: test sayısı ile ürün karmaşıklığı arasındaki ilişki ölçülmüyor (kapsam raporu depoda yok), testlerin büyük kısmı davranış değil "modül var mı / JSON alanı doğru mu" tipi. `tests/test_live_guard.py` **69 KB** — tek test dosyası, yine dev dosya.

CI (`.github/workflows/ci.yml`): lint + type-check + test + güvenlik taraması (bandit, SBOM, deps-update). Python 3.12. **Ancak** CI `main/develop` dallarında çalışıyor; yerelde 1.761 değişik dosya birikmiş durumda — yani CI'ın gördüğü kod ile çalışan kod aynı değil.

---

## 5. UI / görsel değerlendirme

### 5.1 Tasarım sistemi: kısmen var, tutarlı uygulanmıyor

**Var olanlar (somut):**
- `ui/motion.py` — gerçek token seti: `--hsc-dur-micro: 120ms`, `--hsc-dur-state: 200ms`, `--hsc-dur-panel: 260ms`, `--hsc-stagger: 60ms`, `prefers-reduced-motion` desteği, `stagger()` yardımcı fonksiyonu. **Bu iyi bir hareket dili.**
- `ui/visual.py` — koyu tema paleti: `#0b1220` (zemin), `#16243a`/`#1c3a60` (yüzey), `#34D399` (pozitif), `#E2E8F0`/`#CBD5E1`/`#94A3B8` (metin kademeleri), `#60A5FA`/`#93C5FD` (vurgu). Birincil renk sayısı az, kontrast mantığı tutarlı.
- `ui/style.py`, `ui/components.py`, `ui/components/`, `ui/theme_prefs.py` — bileşen katmanı mevcut.

**Sorun:** bu token'lar **CSS enjeksiyonu** ile sayfalara giriyor; her sayfa kendi `st.markdown(...unsafe_allow_html=True)` bloklarını yazıyor. 45 sayfada ortak bir "layout/section/metric" bileşeni zorunlu değil. Sonuç: aynı kavram (ör. risk kartı) sayfadan sayfaya farklı görünüyor.

**Somut tutarsızlık kanıtı:** `app_pages/ana_panel.py:22`:

```python
st.error("### DURAKLAT · Net: -0,216% · CANLI KAPALI", icon=":material/lock:")
```

Bu **sabit metin**. Gerçek P&L ne olursa olsun her açılışta "-0,216%" yazıyor. Kullanıcı bunu ölçülmüş bir değer sanır. Panel genelinde "dürüstlük" iddiası (README: "sahte veri üretilmez") ile doğrudan çelişen tek satır.

### 5.2 Bilgi hiyerarşisi ve kalabalık

- Menüde **45 sayfa** var (`st.Page` sayısı). README "26 sayfa" diyor, dokümantasyon "31 sayfa", gerçek **45**. Sayfa sayısı üç ayrı yerde üç farklı.
- Buna karşılık "Akıllı Panel" iddiası "açılışta 3 adım" diyor; ürünün asıl sorunu **hangi ekranın ne için olduğunun anlaşılmaması**. Örnek yığın: `ana_panel`, `akilli_panel`, `anlik`, `canli`, `bot`, `bot_durumu`, `sistem_durumu`, `otonom_durum`, `yonetim_merkezi`, `kar_merkezi`, `terminal` — 10 ekran, hepsi "durum/karar" anlatıyor.
- `ana_panel.py` ilk 70 satır: `st.error` banner → `st.caption` → watchlist + alarm metrikleri → expander → … Yani sayfa **açılışta 4 farklı bilgi türünü aynı ekrana** yığıyor; hiyerarşi yok.

### 5.3 Ekran görüntüleri — mevcut olanlar UI değil

`docs/screenshots/` içinde **4 dosya** var: `logo.png` ve üç `matplotlib` çıktısı (`01-teknik-analiz.png`, `02-sinyal-grafik.png`, `03-backtest-grafik.png`). Bunlar **panel ekran görüntüsü değil, CLI'nin ürettiği statik grafikler.** Yani ürünün arayüzü için depoda tek bir görsel kayıt yok.

Grafiklerin kendisi (incelendi): üç panelli düzen (fiyat+SMA/BB, RSI, MACD), Türkçe eksen etiketleri, AL/SAT işaretleri, okunabilir ızgara. **Güçlü taraf:** renk seçimi makul, gösterge panelleri hizalı. **Zayıf taraf:** (a) yalnızca 4 SMA/BB çizgisi + tek renk ailesi, karanlık tema ile uyumsuz beyaz zemin; (b) RSI panelinde 30/70 bantları kesikli, ancak **gösterge değerleri sağ eksende yok**; (c) hacim paneli yok — teknik analizde büyük eksik; (d) `AL/SAT` okları grafiğin sağ kenarında üst üste biniyor (THYAO örneğinde 6 işaret aynı bölgede).

### 5.4 Mobil / Flutter

**Ölçülen:** `app/lib` 61 dosya, 8.652 satır. `main.dart` 1.831 satır ve **tek bir `Scaffold`** (satır 1295) + `full_ui_screen.dart`. Yani mimari "tek ekran + çekmece/panel" modeli; klasik anlamda sayfa yönlendirmesi (Navigator/routes) yok, `screens/` dizini yok.

**Değerlendirme:** Flutter tarafı bir **istemci kabuğu**: `core/*.dart` dosyalarının çoğu (decisions, health_panel, portfolio, risk, weekly, journal, freshness, audit_report, …) backend endpoint'lerinin **istemci tarafı modelleri** (`protocol.dart`, `ws_client.dart`). Özellik bağlantısı var ama yüzey dar: karar listesi, portföy, sağlık, ayarlar. Grafik (`fl_chart`), replay (`chart_replay.dart` 515 satır) ve strateji kurucu (`strategy_builder.dart` 965 satır) kod olarak mevcut — bunların gerçekten ekrana bağlı olduğunu **doğrulamadım** (uygulama çalıştırılmadı).

**Tutarlılık:** mobil, Streamlit panelinin Türkçe terimlerini ve "CANLI İŞLEM KAPALI" başlığını (main.dart:90) koruyor; iyi. Ancak iki ayrı UI kodu (Streamlit + Flutter) aynı bilgi mimarisini iki kez uyguluyor — uzun vadede en pahalı tekrar.

### 5.5 Kullanılabilirlik bulguları (öncelik sırasıyla)

1. **Sabit metinli uyarı** (`ana_panel.py:22`) — güven kaybı. (Kritik)
2. **45 sayfa, hiyerarşi yok** — kullanıcı nereden başlayacağını bilemez. (Kritik)
3. **Boş durumlar:** sayfaların çoğu `if not data: return` benzeri erken çıkışla sessizce boş kalıyor; `except: pass` blokları boş ekranı "normal" gösteriyor. (Önemli)
4. **Onboarding:** `ui/guide_ui.py`, `ui/training_tour.py`, `core/onboarding.dart` var; ama ilk kullanımda 45 sayfa menüsüyle karşılaşan kullanıcı için rehber, menü yükünü azaltmıyor. (Önemli)
5. **Grafik okunabilirliği:** hacim paneli yok, sağ eksende değer etiketleri yok, işaret çakışması. (Önemli)
6. **Mobil uyum:** `streamlit_app.py` içinde `_MOBILE` tespiti, hamburger menü, `mobile_layout` var — ciddi emek harcanmış. Ancak 45 sayfanın mobilde tek sütuna indirilmesi sayfa bazında elle yapılmış (`ana_panel` içinde `if _mobil: st.caption(...) else: st.columns(3)` gibi). Yani mobil uyum **sayfa sayfa yamalanmış**, sistemik değil. (Önemli)

---

## 6. İnternet karşılaştırması

> Aşağıdaki satırlar **7 Aralık 2026** tarihli web kaynaklarına dayanır. Matriks/Foreks/KAP için doğrulanmış karşılaştırma kaynağı bulamadım; bu üçü için yorum yapmıyorum.

### 6.1 Açık kaynak bot/framework tarafı

| Proje | Mimari | Öne çıkan | Bizde olan | Bizde olmayan / fark |
|---|---|---|---|---|
| **Freqtrade** (GPL-3, ~57k★) | Event-driven, ccxt ile borsa soyutlaması | `protections` (StoplossGuard, CooldownPeriod, MaxDrawdown), `hyperopt`, FreqAI (adaptif ML), dry-run, Telegram + REST API + webUI | `borsa_bot/guards.py` neredeyse birebir aynı kavramlar; paper trading var | Hyperopt/parametre arama yok (FreqAI benzeri yok), tek borsa ailesi, Telegram/webUI kontrol yok |
| **Hummingbot** (Apache-2, ~21k★) | Async, connector tabanlı | Market making / arbitraj stratejileri, çok borsa, Dashboard | `ui/grid_research.py`, `ui/arbitraj.py` fikir olarak var | Likidite/maker-modelleme altyapısı yok; order book stratejileri üretim seviyesinde değil |
| **Jesse** (MIT, ~9k★) | Event-driven, temiz strateji DSL | Sade strateji sözdizimi, doğru backtest, backtest→live | `borsa_bot/strategy_serializer.py` (334 satır) + `strategy_schema.json` | Kullanıcıya açık, dokümante edilmiş tek strateji dili yok; strateji şeması iç kullanımda |
| **QuantConnect LEAN** (Apache-2) | C# çekirdek + Python API, event-driven | Aynı kod backtest ve live, çok varlık sınıfı, 20+ broker, gerçekçi fill/slippage/fee modelleri | Backtest + sembol soyutlaması var | Broker soyutlaması tek borsa; komisyon modeli basit; çok varlık (VİOP, tahvil, döviz) yok |
| **backtrader** (GPL-3) | Event-driven | Olgun API, çoklu veri beslemesi | `borsa_bot/backtest.py` benzer işlevde | backtrader Nisan 2023'ten beri bakımsız — **örnek alınacak tarafı değil**, uyarı niteliğinde |
| **vectorbt** (Apache-2 + Commons Clause) | **Vektörel** (Numba) | Binlerce parametre kombinasyonunu saniyeler içinde tarama, portfolio simülasyonu | Yok — mevcut backtest döngüsel | Parametre taraması/optimizasyon altyapısı tamamen eksik |
| **OctoBot** (açık kaynak + Cloud) | Async producer-consumer (`async_channel`) | "Tentacles" eklenti modeli (evaluator/strategy/trading mode ayrı), web UI, DCA/Grid modları, TradingView sinyal otomasyonu, backtest + paper | Modül ayrımı var (`borsa_bot` + `ui`) ama eklenti sözleşmesi yok | Strateji **eklentisi** olarak eklenebilir bir mimari yok; her yeni fikir `ui/`'ye dosya olarak ekleniyor (50 referanssız modülün nedeni) |

**Çıkarım:** Mimari tercih (event-driven, ayrı risk katmanı, fail-closed kapı) **Freqtrade/LEAN çizgisine yakın ve doğru.** Eksik olan, bu mimarinin üstüne oturan **araştırma/optimizasyon katmanı** (vectorbt/Freqtrade hyperopt karşılığı) ve **eklenti sözleşmesi** (OctoBot tentacles karşılığı).

### 6.2 Veri/analiz platformları

| Platform | Öne çıkan | Bizde olan | Bizde olmayan |
|---|---|---|---|
| **TradingView** | 400+ yerleşik gösterge, 110+ çizim aracı, **Bar Replay** (9 hız), çoklu zaman dilimi, bulut alarmlar, Pine Script | `ui/chart_replay.py` + backend `/replay/*` endpoint'leri (8 route) — kavram var | Grafik etkileşimi (çizim, gösterge ekleme), kullanıcı tanımlı formül dili, bulut alarm |
| **Finviz** | Tek sayfada temel+teknik filtre, heatmap, insider, hızlı tarama | `ui/screener.py`, `app_pages/tarayici.py`, 804 sembol taraması | Heatmap/sektör ısı haritası, temel veri filtreleri (F/K, PD/DD), insider/ownership |
| **Investing.com** | Temel veri + screener + haber/ekonomik takvim entegrasyonu | `ui/economic_calendar.py` (33 satır — **ince**), `ui/event_risk` | Dolu ekonomik takvim, haber akışı, temel analiz raporları |
| **Composer** | No-code "symphony" editörü + AI ile strateji üretimi + otomatik rebalance | `ui/strategy_comparison.py`, `ui/param_versions` | Görsel/no-code strateji kurucu, AI ile strateji taslağı |
| **TrendSpider** | No-code strateji testi, çoklu zaman dilimi koşul, ML Strategy Lab, bulut bot | Backtest + çoklu zaman dilimi analizi (`ui/timeframe_analysis.py`) | Görsel kural kurucu, ML model eğitimi, bulut çalıştırma |

**Çıkarım:** Ürün, TradingView/Finviz'in **"tek ekranda hızlı cevap"** özelliğini hedefliyor ama buna karşılık gelen tek bir yoğun ekran yerine 45 dağınık sayfa sunuyor. Asıl rekabet avantajı **BIST + KAP + Türkçe + paper-trading + maliyet sonrası net beklenti** olabilir; bu eksenlerde rakipler zayıf.

---

## 7. Eksikler — önceliklendirilmiş

### KRİTİK (gerçek para/doğruluk riski)

1. **Edge gate bypass'ı** — `ui/order_gate.py → edge_status()` içindeki 4-alanlık muafiyet. *Neden:* kanıt iddiasını çürütür. *Kimde var:* Freqtrade/LEAN'de "kanıt" istatistik motorunun çıktısıdır, elle yazılan dosya değil.
2. **Tek emir/otonom yetki için imzalı, değiştirilemez kanıt** — `edge_verdict.json` düz JSON. *Neden:* dosyayı düzenleyen herkes kapıyı açar. *Çözüm yönü:* HMAC + üretici süreç kimliği, dosya bütünlüğü.
3. **Parametre optimizasyonu / walk-forward yok** — `ui/purged_cv.py`, `ui/purged_validation.py`, `ui/locked_holdout.py` **referanssız**; backtest tek geçişli. *Neden:* "edge var mı" sorusu bu olmadan cevaplanamaz. *Kimde var:* Freqtrade hyperopt, vectorbt, LEAN.
4. **Tek doğruluk kaynağı yok (backend ↔ Streamlit)** — iki sinyal motoru, iki portföy, iki rate-limit. *Neden:* aynı anda iki farklı P&L doğru olabilir.
5. **Ürün yüzeyi 45 sayfa** — hiyerarşi yok, sabit metinli banner. *Neden:* kullanıcı güveni ve kullanılabilirlik.

### ÖNEMLİ

6. **Strateji eklenti sözleşmesi yok** — 50 referanssız `ui/` modülünün kök nedeni. OctoBot "tentacles" modeli referans.
7. **Maliyet/komisyon modeli tek katsayı** — `ui/fee_model.py`, `ui/fee_calibration.py` var ama `order_gateway` içinde sabit varsayımlar; BIST komisyon+BSMV+fark tablosu belgeli değil. *Neden:* net beklenti hesabının doğruluğu buna bağlı.
8. **Temel veri katmanı yok** — F/K, PD/DD, bilanço, temettü, halka açıklık yok. Finviz/Investing'in en güçlü olduğu yer.
9. **Hacim paneli / grafik etkileşimi** — `ui/visualize.py` (96 satır) statik matplotlib. TradingView seviyesi beklenmiyor ama en azından hacim + etkileşimli mum (Plotly/Altair) gerekli.
10. **Ekonomik takvim ve KAP entegrasyonu ince** — `ui/economic_calendar.py` 33 satır.
11. **Log/araç çıktısı disiplini** — 5 MB+ `ruff/mypy` çıktısı, `DENETIM_PAKETI.zip`, `build_exe/` depoda.
12. **Tek seferlik scriptler kökte** (39 `.py`) — hangisi üretim, hangisi tarihsel belirsiz.
13. **Yedekleme şifresiz** — `users/` JSON'ları ve `admin_master.key` aynı klasörde.

### OLSA DA OLUR

14. **Telegram/Discord kontrol** — Freqtrade/OctoBot'ta standart; burada `ui/notify.py` var (webhook) ama bot komut arayüzü yok.
15. **Çoklu borsa** — `binance_global.py` 46 satır, iskelet. BIST odaklı üründe öncelik değil.
16. **ML katmanı** — `ui/ml_filtre.py` var; FreqAI/TrendSpider ML Lab seviyesinde değil ve gerekmiyor.
17. **Topluluk/paylaşım** — TradingView tarzı fikir paylaşımı; tek kullanıcılı üründe gereksiz.
18. **Web (tarayıcıdan çok kullanıcılı) dağıtım** — şu an yerel Streamlit + yerel Flutter. Sunucu tarafı olgunlaşmadan erken.

---

## 8. Yol haritası (6 hafta, 4 faz)

Varsayım: 1 geliştirici, yarı zamanlı–tam zamanlı arası (~25-30 saat/hafta). Eforlar **adam-gün**.

### Faz 0 — Güvenlik ve temizlik (Hafta 1, ~5 gün)

**Hedef:** Gerçek para yoluyla ilgili belirsizliği sıfırla; depoyu derlenebilir/temiz hale getir.

**İşler:**
1. `edge_status()` bypass bloğunu kaldır; `edge_verdict.json` için HMAC imza + üretici kimliği ekle (1.5 gün).
2. `HSC_ALLOW_REAL_ORDERS` insan yolunu **kaldır** veya varsayılan derlemede derleme-zamanı sabitiyle kapat; tek açma yolu bırak (1 gün).
3. `ruff_output.txt`, `mypy_output*.txt`, `DENETIM_PAKETI.zip`, `build_exe/`, `dist_windows/` → `.gitignore` + arşiv klasörüne taşı (0.5 gün).
4. Kökteki 39 tek seferlik scripti `scripts/arsiv/` altına taşı, kalan 4-5 tanesini `scripts/` altında belgele (0.5 gün).
5. `users/` için şifreli yedek (age/GPG veya en azından `zip -e`) + `admin_master.key` ayrı konum (0.5 gün).
6. **1.761 değişik dosyayı** anlamlı commit'lere böl (mekanik) (1 gün).

**Bitti tanımı:** `python -c "from ui import order_gate; print(order_gate.status())"` bypass'sız çalışıyor; `git status` temiz; depo boyutu küçüldü; gerçek emir yalnızca tek bir kod yolundan açılabiliyor ve bu yol testle kanıtlanmış.
**Bağımlılık:** yok.

### Faz 1 — Tek doğruluk kaynağı kararı (Hafta 2-3, ~8 gün)

**Hedef:** "Backend mi, Streamlit mi?" sorusunu kapat.

**İşler:**
1. Karar dokümanı: hangi katman ürün, hangisi deneysel. (Öneri: Streamlit + `borsa_bot` ürün; backend yalnızca mobil köprü için ince bir API.) (0.5 gün)
2. `backend/app/services/signal_engine.py` içindeki **çift göstergeleri** sil; tek kaynak `borsa_bot/indicators.py` olsun, backend onu import etsin (1 gün).
3. Portföy/sinyal için tek modül; `ui/portfolio.py` ile `backend/…/portfolio.py` birleştir (2 gün).
4. Rate-limit bütçesini tek yere al (`core/rate_limit.py` mantığını `ui/order_gateway`'e bağla) (1 gün).
5. `backend/app/api/` boş dizinini doldur veya kaldır; `main.py` route'larını router'lara böl (1.5 gün).
6. `docker-compose.yml`'i gerçeğe göre güncelle: kullanılmayan `worker` servisini kaldır (0.5 gün).
7. Bu birleştirme için karakterizasyon testi: eski iki motorun aynı veride aynı sinyali verdiğini kanıtlayan test (1.5 gün).

**Bitti tanımı:** Aynı sembol+tarih için tek bir sinyal ve tek bir portföy değeri üretiliyor; iki uygulama kalmadı; CI bu birleşik yolu test ediyor.
**Bağımlılık:** Faz 0 (temiz ağaç).

### Faz 2 — Kanıt ve optimizasyon katmanı (Hafta 3-5, ~10 gün)

**Hedef:** "Edge var mı?" sorusunun makine tarafından **dürüstçe** cevaplanması.

**İşler:**
1. `ui/purged_cv.py` + `ui/purged_validation.py` + `ui/locked_holdout.py`'yi ürüne bağla; referanssız modülleri ya kullan ya sil (2 gün).
2. Walk-forward + purged K-fold çalıştıran tek komut: `python -m borsa_bot.validate --symbol THYAO.IS` (2 gün).
3. Parametre taraması: `borsa_bot/backtest.py` üzerine vektörel ızgara arama (vectorbt bağımlılığı eklemeden, numpy ile) (2.5 gün).
4. Gerçekçi maliyet modeli: BIST komisyon + BSMV + spread + slippage tablosu, tek yerden (`ui/fee_model.py`), backtest ve canlı aynı fonksiyon (1.5 gün).
5. `edge_verdict.json`'u bu komutun çıktısı olarak üret; elle yazım imkânsız (imza) (1 gün).
6. Rapor: DSR, PBO, OOS beklenti, işlem sayısı, maxDD — `reports/edge_<tarih>.json` (1 gün).

**Bitti tanımı:** Tek komutla bir sembol için walk-forward kanıt raporu üretiliyor; rapor dosyası imzalı; kapı bu dosyayı okuyor; elle düzenlenmiş dosya kapıyı **açmıyor** (test).
**Bağımlılık:** Faz 1 (tek sinyal motoru).

### Faz 3 — Arayüz sadeleştirme + görsel sistem (Hafta 5-6, ~8 gün)

**Hedef:** 45 sayfa → 10-12 ekran; ölçülmüş veri, sabit metin yok.

**İşler:**
1. Bilgi mimarisi: 4 ana bölüm (Bugün / Portföy / Araştırma / Sistem) altında 10-12 sayfa; kalan 33 sayfa "Gelişmiş" altına veya arşive (1 gün).
2. Sabit metinleri temizle — `ana_panel.py:22` dahil, tüm `st.error/warning` metinlerini gerçek state'ten üret (0.5 gün).
3. Bileşen sözlüğü: `ui/components.py` içine `metric_card`, `risk_badge`, `section`, `empty_state`, `error_state` — 45 sayfada zorunlu kullanım (2 gün).
4. Boş/hata durumları: her sayfada "veri yok / veri bayat / hata" için tek tip görsel (1.5 gün).
5. Grafikler: hacim paneli + sağ eksende değer + işaret çakışması çözümü (`ui/visualize.py`) (1.5 gün).
6. `docs/screenshots/`'a **gerçek panel** ekran görüntüleri (masaüstü + mobil) — şu an yok (0.5 gün).
7. Sayfa sayısını README/docs'ta tek yerden güncelle (0.5 gün).

**Bitti tanımı:** Menüde ≤12 sayfa; her sayfa aynı bileşen sözlüğünü kullanıyor; hiçbir ekranda sabit sayı/metin yok; hacim paneli var; depoda gerçek UI görselleri var.
**Bağımlılık:** Faz 0 (temiz ağaç). Faz 1 ile paralel yürüyebilir.

### Faz 4 — Kapanış ve ölçüm (Hafta 6, ~4 gün)

**İşler:**
1. Test kapsamı raporu (`pytest --cov`) + hedef: çekirdek (`borsa_bot`, `order_gate`, `order_gateway`, `risk_brakes`) ≥ %80 (1 gün).
2. `ki` CI'ı gerçek dallara bağla; PR zorunlu; kapsam eşiği (0.5 gün).
3. 30 günlük paper-forward koşu planı + günlük rapor otomasyonu (1 gün).
4. Doküman konsolidasyonu: 40+ kök `.md` → 5 doküman (README, RUNBOOK, GÜVENLİK, MİMARİ, YOL HARİTASI) (1 gün).
5. Ölçüm: sinyal kalitesi (isabet, net beklenti), veri tazeliği, hata oranı — panoya tek ekran (0.5 gün).

**Bitti tanımı:** Kapsam raporu var ve eşiği geçiyor; paper-forward koşu otomatik raporluyor; dokümantasyon 5 dosyaya indi.
**Bağımlılık:** Faz 2 + 3.

### Faz bağımlılık grafiği

```
Faz 0 (güvenlik/temizlik)
   ├─→ Faz 1 (tek kaynak) ─→ Faz 2 (kanıt/optimizasyon) ─→ Faz 4 (kapanış)
   └─→ Faz 3 (UI sadeleştirme) ──────────────────────────┘
```

**Toplam efor:** ~35 adam-gün ≈ 6 hafta (yarı zamanlı) veya 3 hafta (tam zamanlı).

### Yol haritasında bilinçli olarak **yapılmayacaklar**

- Yeni gösterge/strateji eklemek (önce kanıt altyapısı).
- Flutter'a yeni ekran (önce Streamlit sadeleşsin).
- Çoklu borsa / VİOP / kripto genişlemesi.
- Gerçek emir açmak. **Bu yol haritasının hiçbir fazı gerçek alımı açmayı hedeflemez**; hedefi, açıldığında ne olduğunun dürüstçe ölçülebilir olmasıdır.

---

## 9. İncelemenin sınırları (dürüstlük notu)

Okunmayanlar / doğrulanmayanlar:

- `users/` altındaki sır dosyalarının **içeriği** (talimat gereği).
- **Hiçbir kod çalıştırılmadı**: testler, Streamlit, Flutter, backend, Docker. "Çalışıyor" ifadeleri kod okumasına dayanır, çalıştırma kanıtına değil.
- **Ekran görüntüsü alınmadı**: UI değerlendirmesi kod + depodaki 3 matplotlib grafiği üzerinden. Gerçek panelin görsel kalitesi (hizalama, taşma, kontrast) **görülmedi**.
- Flutter uygulamasının hangi özelliklerinin gerçekten ekrana bağlı olduğu **doğrulanmadı**; yalnızca modül envanteri ve `main.dart` yapısı incelendi.
- `ui/` modüllerinin referanssız sayımı **metin tabanlı bir grep** ile yapıldı; dinamik import (`importlib`, `getattr(module, ...)`) varsa yanlış pozitif olabilir. Örnek: `ui/glossary.py` bir sözlük olarak farklı yoldan kullanılıyor olabilir.
- `borsa_bot/exchanges/binance_global.py` içindeki futures yöntemlerinin tamamı okunmadı (46 satır + üretici script).
- Matriks/Foreks/KAP için doğrulanmış karşılaştırma kaynağı bulunamadı; bu platformlar hakkında yorum yapılmadı.

---

## 10. Tek cümlelik teşhis

Bu proje **doğru güvenlik içgüdülerine sahip** (merkezi emir kapısı, kill-switch, fail-closed guard'lar, offline test fixture'ı) ama **kapsam disiplinini kaybetmiş** (408 UI modülünün 50'si ölü, 45 sayfa, iki paralel backend, 1.761 commit'lenmemiş dosya) ve en kritik iddiası olan "kanıta bağlı otonomi" **kendi kodunda bir bypass taşıyor**. Önümüzdeki 6 hafta yeni özellik değil, **kanıtı sağlamlaştırma + yüzeyi küçültme** haftaları olmalı.
