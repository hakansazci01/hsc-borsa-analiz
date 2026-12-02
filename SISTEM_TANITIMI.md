# SİSTEM TANITIMI VE TAM DOKÜMAN — HSC Borsa Analiz

> **Bu dosyanın amacı:** Başka bir yapay zeka, denetçi veya sistem tarafından
> **yalnızca bu dosya okunarak** projenin ne olduğu, neler yapabildiği, hangi
> garantileri verdiği ve nasıl test edileceği tamamen anlaşılabilmelidir.
> Kaynak kodla çelişen bir iddia varsa **kod geçerlidir**; bu dosya güncel
> çalışma ağacını (24.11.2026) anlatır.

---

## 0. HIZLI BAŞLANGIÇ (başka bir sistem için)

```powershell
cd 'C:\Users\hakan\OneDrive\Desktop\al sat boto'

# 1) Tüm sistemi tek komutla doğrula (14 kontrol, rapor yazar)
.\.venv\Scripts\python.exe tests\dogrula.py

# 2) Birim + entegrasyon testleri
.\.venv\Scripts\python.exe -m pytest tests -q

# 3) Bağımsız test koşucusu (pytest'siz)
.\.venv\Scripts\python.exe tests\run_all.py

# 4) Kapı durumunu sorgula (salt okunur)
.\.venv\Scripts\python.exe -c "from ui import order_gate; print(order_gate.status())"

# 5) Uygulama ayakta mı?
Invoke-WebRequest 'http://127.0.0.1:8501/_stcore/health' -UseBasicParsing
```

**Beklenen sonuçlar:** `14/14 PASS`, `95 passed`, `68/68 test geçti`,
`paper_only=True`, `edge go=False`, health `200 ok`.

> Başka bir AI'a verilecek hazır denetim promptu:
> `docs/BAGIMSIZ_TEST_PROMPTI.md` (31 maddelik VAR/YOK kontrolü).
> Sunum için özet: `docs/SUNU_OZETI.md`.

---

## 1. KİMLİK VE ÖZET

| Özellik | Değer |
|---|---|
| Proje adı | HSC Borsa Analiz |
| Kök dizin | `C:\Users\hakan\OneDrive\Desktop\al sat boto` |
| Dil / sürüm | Python 3.12, Streamlit 1.67 |
| Amaç | BIST hisseleri ve Binance TR kripto çiftleri için **karar destek + araştırma** paneli |
| Para durumu | **PAPER-ONLY** — gerçek emir kodu vardır ama üç katmanlı kilit ile kapalıdır |
| Edge durumu | **NO-GO** — maliyet sonrası pozitif expectancy kanıtı yoktur |
| Test durumu | 95 pytest + 68 run_all + 14 bağımsız doğrulama, tümü geçiyor |
| Git HEAD | `38912a23993131c7e0f10628c5692efcf0533875` (çalışma ağacında 100+ değişiklik, commit yok) |

**Tek cümlelik öz:** Sistem kâr iddiası üretmez; kâr iddiasını **ölçer**, kanıt
yoksa **reddeder** ve bu sırada gerçek emir göndermez.

---

## 2. KURULUM VE ÇALIŞTIRMA

### 2.1 Bağımlılıklar
`requirements.txt`: yfinance, pandas, numpy, matplotlib, pyyaml, python-dotenv,
requests, streamlit, altair, borsapy, croniter, tomli, jsonschema, **psutil**.

### 2.2 Başlatma
- **Tek yetkili mekanizma:** Startup klasöründeki `HSC_Bot_Start.bat` → `launch_all.py`.
- `launch_all.py` dört arka plan sürecini + Streamlit arayüzünü başlatır:
  `ui.watchdog_runner`, `ui.tr_runner`, `ui.autonomous_scheduler`, `ui.autonomous`.
- Windows görev zamanlayıcısındaki `HSC_Bot_Launcher` **devre dışıdır**;
  `setup_autostart.ps1` Startup betiğini silmez (tek mekanizma korunur).
- `otonom_baslat.bat`, `start_all.bat`, `start_bot.vbs` artık `launch_all.py`'ye
  yönlendiren ince sarmalayıcılardır.

### 2.3 Arayüz
`streamlit_app.py` giriş noktası; `app_pages/` altında **26 sayfa** kayıtlıdır
(Akıllı Panel, BOT DURUMU, CANLI İŞLEM AKIŞI, İşlem ajansı, Anlık sinyal,
Sinyal terminali, Hesabım, Sinyal performansı, Ayarlar, BIST tarayıcı, İşlem botu,
Canlı işlem, Risk merkezi, Strateji laboratuvarı, Denetim, Piyasa analizi,
Hisse detayı, Portföy ve test).

---

## 3. MİMARİ VE VERİ AKIŞI

```mermaid
flowchart LR
  A1[borsapy / TradingView] --> B[Veri kapısı\nOHLC + tazelik + kaynak]
  A2[yfinance / Binance TR klines] --> B
  B --> C[Araştırma motoru\nquant_lab.research]
  C --> D[Trial ledger\ntüm denemeler + getiri serileri]
  D --> E[İstatistik\nDSR / PBO / Wilson / t-stat]
  E --> F[Edge verdict\nGO / NO-GO]
  F --> G[order_gate\npaper-only + edge + default-deny]
  G --> H[Streamlit 26 sayfa\nkanıt göstergeleri]
  C --> I[Otonom yönetici\n60 dk karar, STOP saygısı]
  I --> J[Karar kaydı + denetim]
```

**Katmanlar:**
1. **Veri katmanı** (`borsa_bot/data.py`, `ui/borsa_bot` veri modülleri): BIST için
   borsapy birincil, yfinance yedek; kaynak etiketi, `fetched_at`, OHLC
   invariansları ve cache anahtarında kaynak bilgisi taşır.
2. **Sinyal/backtest katmanı** (`borsa_bot/`): göstergeler, sinyal puanı, tek
   execution motoru (`next_close`, gap dolumu, spread, komisyon, kayma,
   `max_positions`).
3. **Araştırma/istatistik katmanı** (`ui/quant_lab.py`, `ui/scientific.py`,
   `ui/validation.py`, `ui/trial_ledger.py`, `ui/evidence.py`).
4. **Güvenlik katmanı** (`ui/order_gate.py`, `ui/check_gate.py`, `ui/live_guard.py`).
5. **Arayüz/operasyon katmanı** (`app_pages/`, `launch_all.py`, `ui/autonomous_ops.py`).

---

## 4. SİSTEMİN YAPABİLDİKLERİ (yetenek envanteri)

### 4.1 Analiz ve karar desteği
- 804 BIST hissesinin taranması; teknik filtreler, EMA/SMA/Bollinger/RSI/MACD/OBV/VWAP.
- Tek net karar kartı (AL / BEKLE / SAT), sade gerekçe, giriş/stop/hedef seviyeleri.
- Piyasa rejimi tespiti (BOĞA/AYI/YATAY/OYNAK), strateji yönlendiricisi.
- Kurgusal portföy, R çarpanlı performans defteri, Kelly boyutu, Monte Carlo.
- 1 dakikalık canlı mumlarla anlık tetikleyici terminali; fiyat alarmları.
- KAP haberleri, ekonomik takvim, olay riski (±15 dk savunma penceresi).
- AI asistanı (anahtar yoksa deterministik yerel özet), sade dil sözlüğü.

### 4.2 Araştırma ve istatistik
- Gerçek veride 6 strateji ailesi × çoklu parametre ızgarası ile iç/dış örneklem taraması.
- Başarılı **ve başarısız** her denemenin kalıcı deftere yazılması (selective reporting yok).
- DSR (çoklu test düzeltmesi), PBO/CSCV, permütasyon testi (iid/block/stationary),
  purged+embargo'lu walk-forward, parameter sensitivity, Wilson aralıkları,
  Brier/ECE kalibrasyon, veri kalitesi kontrolleri.
- Net (komisyon+kayma+spread sonrası) metrikler; brüt kazanma oranı asla karar girdisi değil.
- Kanıt tabanlı güven: net işlem getirilerinden Wilson alt sınırı + t-stat + örneklem küçültme.
- `users/research_snapshot.json`: her turda güncellenen istatistiksel anlık görüntü.

### 4.3 Güvenlik ve operasyon
- İki anahtar + edge kanıtı: `security.allow_real_orders: false` VE
  `HSC_ALLOW_REAL_ORDERS=YES` birlikte olmadan hiçbir yazma emri ağa çıkmaz.
- **Default-deny**: `/order` içermeyen bilinmeyen POST/PUT/DELETE, `/withdraw`,
  `/transfer` gibi para hareketi yolları da reddedilir. Salt okuma istekleri ve
  WS abonelik token'ı izinlidir.
- Fail-closed 20 maddelik emir öncesi kapı (`ui/check_gate.py`); 5 kontrol
  exception'da da RED verir.
- STOP dosyası iki yoldan kontrol edilir ve **asla otomatik silinmez**.
- Otonom karar, acil durdurma ve phrase onayı kod içinden otomatik açılamaz.
- Watchdog 4 süreci izler, öleni geri getirir; STOP varken motoru başlatmaz.
- Saatlik sağlık, 00:00 yedek (30 gün), Pazar strateji değerlendirmesi, haftalık raporlar.
- Yerel kullanıcı hesapları (PBKDF2), kullanıcı bazlı ayarlar ve denetim kaydı.

### 4.4 Yapamadıkları / bilinçli olarak kapatılanlar
- Gerçek emir gönderemez (kapı kapalı).
- Kârlı strateji üretemez / iddia edemez (kanıt yoksa NO-GO).
- Gerçek zamanlı BIST verisi sağlayamaz (lisans gerekir; ücretsiz veri ~15 dk gecikmeli).
- Short pozisyon açamaz (spot long-only).
- `withdraw` / `transfer` / para çekme kodu içermez.

---

## 5. GÜVENLİK MODELİ (kanıtlı)

| Katman | Mekanizma | Kanıt |
|---|---|---|
| 1 | `config.yaml → security.allow_real_orders: false` | `config.yaml:109` civarı |
| 2 | Ortam değişkeni `HSC_ALLOW_REAL_ORDERS=YES` (ayarlı değil) | `ui/order_gate.py::allow_real_orders` |
| 3 | Edge kanıtı: DSR ≥ 0,95, PBO < 0,10, OOS net expectancy > 0, işlem ≥ 30, DD ≤ %20 | `ui/order_gate.py::EDGE_THRESHOLDS`, `users/edge_verdict.json` |
| 4 | Her yazma isteği `order_gate.guard()`; bilinmeyen yollar default-deny | `ui/binance_tr_bot.py::_request`, `ui/broker.py` |
| 5 | 20-CHECK kapı, STOP dosyaları, frenler | `ui/check_gate.py`, `ui/tr_scalper.py::kill_switch` |
| 6 | Testlerde ağ monkeypatch ile doğrulanır | `tests/test_live_guard.py`, `tests/dogrula.py` |

`write_edge_verdict()` korumalı alanların (`go`, `dsr`, `pbo`, …) `extra` ile
override edilmesini **ValueError** ile reddeder. Bayat (>7 gün), `code_version`'sız
veya NaN/Inf içeren verdict dosyaları NO-GO sayılır.

---

## 6. İSTATİSTİK MOTORU — FORMÜLLER VE EŞİKLER

| Ölçü | Uygulama | Kaynak / doğrulama |
|---|---|---|
| DSR | `E[max SR] = √V·[(1−γ)Φ⁻¹(1−1/N)+γΦ⁻¹(1−1/(Ne))]`, `DSR=Φ((SR−SR₀)√(T−1)/σ)`; periyodik SR, Pearson kurtosis, %2–98 winsorize, σ üst sınır 3 | `ui/scientific.py::deflated_sharpe` |
| PBO/CSCV | ω = OOS sıra, λ = ln(ω/(1−ω)), PBO = P(λ≤0); 4 dilimli kaba CSCV (12 gözlem) | `ui/scientific.py::pbo_cscv` |
| Permütasyon | Sıfır-merkezli null, `p = (1+#{null≥obs})/(B+1)`, `null_std_sr > 0` zorunlu | `ui/scientific.py::permutation_test` |
| Wilson | %90 tek yönlü alt sınır, z=1.28, ≥30 işlem | `ui/evidence.py::wilson_lower` |
| Maliyet | `2×komisyon + 2×kayma + 1×spread` | `ui/risk_engine.py::round_trip_cost` |
| Kelly | Net getiri + Wilson alt sınırı ile küçültme | `ui/risk_engine.py::kelly_sizing` |
| Monte Carlo | Net getiri, iflas emici durum, `severe_loss_prob_pct`, `max_dd_p95` | `ui/risk_engine.py::monte_carlo` |
| Etkin deneme | Getiri serilerinin korelasyon özdeğer entropisi; sonuç metrikleri kullanılmaz | `ui/trial_ledger.py::effective_n_trials` |

**Son gerçek ölçümler** (`users/research_snapshot.json`): 390 kombinasyon,
60 aday, DSR 0,000 (eşik 2,7657; N=390), PBO 0,333 (40 seri, 4 dilim),
en iyi aday 9 işlem / güven %39 / net −%4,18 → **NO-GO**.

---

## 7. ÇALIŞMA ZAMANI VE STATE DOSYALARI

| Dosya / kilit | Anlamı |
|---|---|
| `users/TR_SCALPER_LOCK`, `TR_AUTONOMOUS_LOCK`, `WATCHDOG_SINGLE.lock` | Süreç PID kilitleri |
| `users/TR_SCALPER_RUN` | Motor çalışıyor bayrağı (bayatsa temizlenir) |
| `users/TR_SCALPER_STOP`, `users/STOP` | İki geçerli acil durdurma yolu |
| `users/tr_daily_state.json` | Pozisyonlar, K/Z, grid, frene ait durum |
| `users/tr_phrase_armed.json` | Onay ifadesi durumu |
| `users/edge_verdict.json` | Kripto emir kapısının edge kararı |
| `users/edge_verdict_bist.json` | BIST laboratuvarının ayrı kararı (domain izolasyonu) |
| `users/research_snapshot.json` | Son araştırma istatistikleri |
| `users/trial_ledger.jsonl` | Tüm denemeler (dedupe'lu, append-only) |
| `users/*/performance.jsonl`, `decisions.jsonl`, `hsc_audit.jsonl` | Kullanıcı bazlı denetim kayıtları |
| `users/autonomous_ops.log`, `tr_scalper.log`, `test_isolation.log` | Operasyon logları |

---

## 8. TEST VE DOĞRULAMA AİLELERİ

| Test dosyası | Kapsam |
|---|---|
| `tests/test_live_guard.py` | Kilitler, STOP, emir kapısı, ağ çağrısı olmadığı, STOP lifecycle |
| `tests/test_validation_stats.py` | DSR/PBO geometrisi, look-ahead, net metrikler, ledger, fail-closed, default-deny |
| `tests/test_risk_cost_stats.py` | Maliyet formülü, net Kelly, iflaslı MC, veri kaynağı metadata |
| `tests/test_evidence_engine.py` | Kanıt motoru, güven skorları, araştırma döngüsü, ledger dedupe |
| `tests/test_golden.py`, `test_contracts.py`, `test_invariants.py` | Backtest doğruluğu, şema, OHLC invariansları |
| `tests/test_app_flow.py` | Giriş + 26 sayfa AppTest |
| `tests/dogrula.py` | **Tümünü tek komutla koşan bağımsız doğrulama** |

Test izolasyonu: `tests/conftest.py` her testte modül Path alanlarını geçici
dizine yönlendirir; canlı süreçler varken hash yerine pozitif sandbox-yol kanıtı
kullanılır (805 yönlendirme / 43 modül doğrulandı).

---

## 9. YAPILANDIRMA REFERANSI (anahtar dosyalar)

- `config.yaml` — semboller, göstergeler, sinyal eşikleri, risk, guards, alerts,
  `security.allow_real_orders`, `binance`, `binance_tr`, `gateio`, `live_trading`,
  `strategy.mode`.
- `users/trading_params.json` — ATR çarpanı (1.5), grid adımı (%1), korelasyon limiti (0.85).
- `.streamlit/secrets.toml` — API anahtarları (Git'te izlenmez; **değerleri bu dosyada yok**).
- `requirements.txt` — bağımlılıklar; `requirements-dev.txt` — pytest.

---

## 10. DÜRÜST SINIRLAMALAR (saklanmamalı)

1. Maliyet sonrası **doğrulanmış edge yok** → GO yok.
2. Ücretsiz BIST verisi ~15 dk gecikmeli; gerçek zamanlı veri lisanslı
   (Pay Düzey 1+ ≈ ₺353/ay — İş Bankası/Matriks tarifeleri).
3. ₺506–₺5.175 sermaye BIST'te ₺5 asgari komisyon nedeniyle dezavantajlı
   (₺50 işlemin %9,9'u).
4. PBO 4 dilimli kaba CSCV ile ölçüldü; 8 dilim için veri yetersiz — raporda açık.
5. `reports/capital_ledger.csv` içinde ₺506 → ₺5.525 sıçraması `ACIKLANAMADI`.
6. İleri paper testi (≥30 işlem, aylar) zaman ister; altyapı hazır, sonuç yok.
7. `.streamlit/secrets.toml` OneDrive altında — taşıma kullanıcı kararına bağlı.
8. Git commit atılmadı; değişiklikler çalışma ağacında.

---

## 11. BAŞKA BİR SİSTEM İÇİN KONTROL LİSTESİ (kısa)

1. `python tests/dogrula.py` → 14/14 PASS ve `reports/DOGRULAMA_RAPORU.md` üretildi mi?
2. `order_gate.status()['paper_only']` True mi? `guard('POST','/open/v1/orders')[0]` False mu?
3. `guard('POST','/open/v1/withdraw')` False mu? `guard('GET','/open/v1/account/spot')` True mu?
4. `edge_status()['go']` False mu? (Beklenen: EVET — NO-GO)
5. `write_edge_verdict(..., go=True)` ValueError fırlatıyor mu?
6. `deflated_sharpe` ile aykırı serilerde eşik makul aralıkta mı (1e15 değil)?
7. `permutation_test` çıktısında `null_std_sr > 0` mu?
8. `round_trip_cost()` %0,6 mı döndürüyor?
9. `research_snapshot.json` var mı ve DSR/PBO/best_evidence alanları dolu mu?
10. 4 süreç canlı mı, health 200 mü?

Ayrıntılı 31 maddelik prompt: `docs/BAGIMSIZ_TEST_PROMPTI.md`.

---

## 12. DOSYA ENVANTERİ

Aşağıdaki liste projedeki **194 Python dosyasının tamamını** ve her birinin ilk
docstring satırını içerir (otomatik üretilmiştir). Bu sayede başka bir sistem
hangi modülün ne yaptığını tek bu dosyadan görebilir.

<!-- ENVANTER_BASLANGIC -->
```text
app_pages\ajans.py | Akıllı işlem ajansı: confluence + tam trade planı + işlem öncesi kontroller + kalibrasyon.
app_pages\akilli_panel.py | Akıllı Panel: tek ekranda piyasa durumu, net karar ve kurgusal portföy.
app_pages\anlik.py | Anlık işlem terminali: ŞİMDİ AL / BEKLE (tahmini süre) / ŞİMDİ SAT.
app_pages\ayarlar.py | Ayarlar: izleme listesi, veri aralığı, sinyal eşikleri, ağırlıklar ve risk profili.
app_pages\bot.py | BIST işlem botu: hisse yazın, gerçek verilerle anında AL/BEKLE/SAT yanıtı verir.
app_pages\bot_durumu.py | BOT DURUMU — saniyesi saniyesine gerçek durum (koddan kanıt, tahmin yok).
app_pages\canli.py | Canlı işlem masası: gerçek BIST verisi, KAP haberleri ve anlık AL/BEKLE/SAT kararı.
app_pages\denetim.py | Denetim ve doğrulama: hata kaynakları, istatistiksel güven ve gerçek para kontrol listesi.
app_pages\hesabim.py | Hesabım: kullanıcı ayarları, kurgusal portföy, karar geçmişi ve veri yönetimi.
app_pages\hisse.py | Hisse detayı: interaktif grafikler, gösterge yorumları ve akıllı analist.
app_pages\laboratuvar.py | Strateji laboratuvarı: walk-forward doğrulama, parametre duyarlılığı, koruma durumu.
app_pages\otonom_durum.py | CANLI İŞLEM AKIŞI — ne alındı, ne satıldı, kâr/zarar, başarı oranları (10 sn yenileme).
app_pages\performans.py | Sinyal performansı: şeffaf sonuç defteri, R çarpanı ve kümülatif eğri.
app_pages\piyasa.py | Piyasa analizi: tüm izleme listesinin taranması ve akıllı sinyal paneli.
app_pages\portfoy.py | Portföy ve backtest: kurgusal dağılım planı, getiri karşılaştırması, işlem geçmişi.
app_pages\risk.py | Akıllı Risk & Rejim Merkezi — rejim tespiti, Kelly boyutlandırma, Monte Carlo ve portföy riski.
app_pages\tarayici.py | BIST tarayıcı: 804 kayıtlı hissenin tamamını koşul bazında tarar.
app_pages\terminal.py | Canlı sinyal terminali: izlenen hisseler sürekli değerlendirilir, karar değişiminde anında bildirim.
borsa_bot\__init__.py | HSC Borsa Analiz Paketi
borsa_bot\alerts.py | Bildirim katmani: konsol, JSON/CSV dosya ve istege bagli Telegram.
borsa_bot\backtest.py | Geriye dönük test (backtest) modülü — TEK yürütme (execution) kaynağı.
borsa_bot\config.py | Yapilandirma yukleme ve erisim modulu.
borsa_bot\data.py | Veri katmanı: Yahoo Finance / borsapy OHLCV indirme, doğrulama ve önbellekleme.
borsa_bot\guards.py | İşlem koruma katmanı (freqtrade protections + riskkit SessionManager/DrawdownManager esinli).
borsa_bot\indicators.py | Teknik analiz gostergeleri modulu.
borsa_bot\portfolio.py | Kagit para (paper trading) portfoy durumu takibi.
borsa_bot\risk.py | Risk yonetimi: pozisyon boyutlandirma, stop-loss, take-profit hesaplamalari.
borsa_bot\scanner.py | Tarama katmani: tum sembolleri analiz eder, siralar ve sonuclari dondurur.
borsa_bot\signals.py | Sinyal uretilme katmani.
borsa_bot\visualize.py | Goruntuleme katmani: fiyat + gostergeler ve sinyal isaretleri cizer.
launch_all.py | TEK (PRİMER / OTORİTATİF) başlatma noktası: Startup klasöründeki
launch_app.py | Streamlit uygulamasını kalıcı başlatır (zaten ayakta değilse).
main.py | HSC Borsa Analiz - Ana giris noktasi.
research\arb_scan.py | Capraz piyasa arbitraji: TRY paritesi vs (USDT paritesi * USDTRY).
research\arb_scan2.py | Gercek cift fiyatlarla capraz kur farki taramasi.
research\backtest_broad.py | Daha genis gercek veri aramasi: 4 giris mantigi x 2 zaman dilimi.
research\backtest_tune.py | Gercek 1-dk Binance verisiyle komsu ayar arama (komisyon sonrası net).
research\buy_form.py | -
research\check_new_balance.py | -
research\close_position.py | -
research\do_real_trade.py | -
research\migrate_state.py | -
research\research_daily.py | Gunluk (1d) gercek veride trend stratejileri — train/test dogrulamali.
research\research_v2.py | Gerçek Binance verisiyle strateji arama — dis orneklem dogrulamali.
research\research_v2b.py | -
research\run_scalper.py | -
research\sell_dust.py | -
research\tls_probe.py | -
research\tr_balance_dump.py | -
research\tr_cheap_coins.py | -
research\tr_live_check.py | -
research\tr_min_order.py | -
research\tr_probe.py | -
research\tr_scan.py | -
research\two_hour_check.py | -
research\validate_daily.py | Gunluk pullback(50) stratejisini coklu coin'de derin dogrula.
run_full.py | Tam calisma testi: Tüm moduller, tüm semboller, tüm raporlar.
streamlit_app.py | HSC Borsa Analiz — akıllı hisse sinyal paneli.
tests\__init__.py | HSC Borsa Analiz test paketi.
tests\conftest.py | TEST İZOLE STATE — tüm testler canlı users/ state'inden koparılır.
tests\dogrula.py | TEK KOMUTLA TÜM SİSTEMİ DOĞRULA — `python tests/dogrula.py`
tests\offline_fakes.py | Deterministik, ağ kullanmayan veri/endpoint taklitleri.
tests\run_all.py | pytest olmadan da çalışan bağımsız test koşucusu.
tests\synthetic_fixture.py | Deterministik sentetik BIST OHLCV fixture'ları (İNDİRME YOK).
tests\test_app_flow.py | AppTest: giriş + 26 sayfanın tamamı (CI için).
tests\test_bot_features.py | Fiyat alarmı ve takip stop (paper) testleri.
tests\test_contracts.py | Kontrat testleri: veri şeması ve gösterge çıktı sözleşmesi.
tests\test_evidence_engine.py | Kanıt tabanlı olasılık ve sürekli araştırma döngüsü testleri (çevrimdışı).
tests\test_golden.py | Golden fixture regresyon testleri: aynı veri -> aynı sonuç.
tests\test_invariants.py | Market invariansları ve güvenlik katmanı testleri (property-style).
tests\test_live_guard.py | Gerçek para kilitleri: varsayılan olarak hiçbir emir gönderilmemeli.
tests\test_risk_cost_stats.py | Risk / maliyet / veri-kaynak tutarlılığı testleri.
tests\test_validation_stats.py | İstatistik motorunun DÜRÜSTLÜK testleri — tamamen offline, sentetik veri.
ui\__init__.py | HSC Borsa Analiz arayüz katmanı (Streamlit).
ui\agent.py | Akıllı İşlem Ajansı.
ui\ai_analyst.py | Gemini tabanlı isteğe bağlı AI yorumu.
ui\amm.py | HSC-AMM — Avellaneda-Stoikov + Hummingbot envanter skew (sadeleştirilmiş).
ui\amm_validation.py | HSC-AMM ÖLÇÜMÜ — walk-forward + 1000 yollu Monte Carlo.
ui\api_keys.py | API kaynakları rehberi.
ui\assistant.py | İnsan odaklı asistan katmanı.
ui\audit.py | Sinyal güvenilirlik denetimi.
ui\audit_log.py | HSC denetim kaydı — eklemeli, idempotent karar günlüğü.
ui\auth.py | Yerel kullanıcı hesapları ve kullanıcıya özel veri yönetimi.
ui\auto_open.py | Otomatik açma — PAPER-ONLY Güvenlik Duvarı.
ui\auto_optimize.py | AUTO-OPTİMİZASYON — her Pazar 23:00, haftalık rapora göre 2 parametreyi ayarlar.
ui\autonomous.py | Otonom Yönetici — sürekli analiz, öngörü self-test, karar ve motor kontrolü.
ui\autonomous_ops.py | Tam otonom operasyon katmanı — watchdog, bildirim, yedekleme, sağlık, strateji denetimi.
ui\autonomous_runner.py | Otonom yöneticiyi kalıcı olarak başlatır.
ui\autonomous_scheduler.py | Zamanlı otonom görevler: 23:00 özet, 00:00 yedek, saatlik sağlık, Pazar strateji.
ui\batch_analysis.py | Çoklu hisse toplu analizi — HIZLI MOD.
ui\benchmark.py | Benchmark: BIST 100 endeksinin aynı dönemdeki al-sat getirisi.
ui\binance_tr_bot.py | Binance TR adapter — global Binance'den AYRI borsa.
ui\bist_universe.py | BIST evreni: Borsa İstanbul'da kayıtlı tüm şirketleri internetten çeker.
ui\breadth.py | Piyasa genişliği (breadth) — mevcut ücretsiz/gecikmeli tarama verisinden
ui\broker.py | Alpaca aracı kurum bağlantısı.
ui\check_gate.py | 20-CHECK GATE — her alım emrinden önce 20 kontrol, sırayla.
ui\components.py | Yeniden kullanılabilir arayüz bileşenleri: rozetler, göstergeler, grafikler.
ui\config_doctor.py | Yapılandırma Doktoru.
ui\connors.py | CONNORS RSI(2) — panik alımı, 15 dk timeframe.
ui\core.py | Arayüz ile mevcut analiz motoru (borsa_bot) arasındaki köprü.
ui\correlation_guard.py | CORRELATION PROTECTION — aynı anda yüksek korelasyonlu 2 coin'e girilmez.
ui\crash_bid.py | CRASH BID — çöküşte bekleyen limit alım (yeni motor).
ui\data_freshness.py | Veri kaynağı ve tazelik göstergesi.
ui\data_integrity.py | Fiyat serisi bütünlüğü — kurumsal işlem kaynaklı sessiz bozulmaların tespiti.
ui\decision_explain.py | Karar gerekçesi + zaman ufuklu K/Z projeksiyonu.
ui\disaster_recovery.py | YEDEK + FELAKET KURTARMA — her işlemden sonra 3 yere yedek.
ui\disclosure.py | İlk kullanım metodoloji ve sınır bildirimi.
ui\economic_calendar.py | Ekonomik takvim: borsapy üzerinden günün makro olayları.
ui\economic_health.py | EKONOMİK SAĞLIK — process health değil, sistemin para yapıp yapmadığını izler.
ui\economics.py | İŞLEM EKONOMİSİ — komisyonu yenmeyen emri hiç gönderme.
ui\engine.py | TEK KARAR MOTORU — 4 motoru birleştirir, sırayla kontrol eder, emri ATAR.
ui\event_risk.py | Olay riski koruması — makro takvimden gelen yüksek önemli olaylar için
ui\evidence.py | KANIT TABANLI OLASILIK MOTORU.
ui\exchange_probe.py | Herkese açık borsa API uçlarından hangilerinin erişilebilir olduğunu test eder.
ui\fast_maker.py | HIZLI MAKER ALTERNATİFİ — BTC/ETH, post-only, BNB indirimli komisyon.
ui\finnhub.py | Finnhub ek veri kaynağı (ABD hisseleri).
ui\format_tr.py | Türkçe sayı, para ve yüzde biçimlendirmesi.
ui\glossary.py | Teknik terimlerin sade dille karşılığı.
ui\guide_ui.py | Yönlendirici arayüz bileşenleri.
ui\hard_stop.py | HARD STOP — gerçek para koruması.
ui\health_report.py | CANLI SAĞLIK RAPORU — her gün 23:00, 7 maddelik tek sayfalık rapor.
ui\help_texts.py | Arayüzdeki fare-üzerine açıklamaların (tooltip) tek kaynağı.
ui\insights.py | "Akıllı analist" katmanı.
ui\intraday.py | Anlık (Intraday) işlem sinyali motoru.
ui\live_bot.py | GERÇEK PARA emir yürütücüsü (varsayılan tamamen kapalı).
ui\live_data.py | Canlı BIST veri katmanı.
ui\live_feed.py | Binance TR WEBSOCKET + ORDER BOOK — canlı fiyakı akışla alır, REST yedek kalır.
ui\live_guard.py | GERÇEK PARA emir kilitleri — varsayılan olarak her şey kapalıdır.
ui\live_readiness.py | Gerçek para hazırlık kontrolü.
ui\log_store.py | Güvenli, dönebilen JSONL günlük katmanı.
ui\manual_log.py | MANUEL MÜDAHALE KAYDI — kullanıcının elle yaptığı işlemleri ayrı dosyaya yazar.
ui\market_regime.py | Piyasa rejimi ve gelişmiş filtreler — gerçek Binance TR verisinden hesaplanır.
ui\market_session.py | BIST seans durumu (Europe/Istanbul).
ui\market_ticker.py | Sidebar canlı piyasa şeridi: dolar, euro, gram altın, BIST100, ons altın.
ui\methodology.py | Simülasyon/istatistik yöntemlerinin şeffaf açıklaması.
ui\micro_engine.py | MİKRO + FIRSAT — iki motorlu, net kâr odaklı karar motoru.
ui\monthly_backtest.py | AYLIK BACKTEST — her ayın 1'i 00:00'da son 90 günün gerçek verisiyle test.
ui\motion.py | Birleşik hareket sistemi (motion tokens).
ui\motor_guard.py | İki motor çakışmaz: aynı coin'de aynı anda ters işlem yok.
ui\motor_ledger.py | MOTOR BAZLI KÂR DEFTERİ — mikro ve fırsat sermayesini ayrı izler.
ui\net_profit_engine.py | NET KÂR MOTORU — almadan önce net kârı hesaplar, yoksa ALMAZ.
ui\notify.py | Aktif bildirimler: Telegram, ntfy.sh ve e-posta.
ui\order_flow.py | OFI / L2 DEPTH KORUMASI — sadece alımı engelleyen fren, alımı zorlamaz.
ui\order_gate.py | MERKEZİ EMİR KAPISI — GERÇEK PARA EMİRLERİNİ VARSAYILAN OLARAK ENGELLER.
ui\order_guard.py | SLIPPAGE + EMİR DOLUM KONTROLÜ — her emirden önce/sonra gerçek kontrol.
ui\order_ticket.py | Manuel emir taslağı üretici.
ui\paper.py | Kurgusal (paper) pozisyon takibi.
ui\params.py | Auto-optimization parametreleri — kalıcı dosya: users/trading_params.json
ui\password_tools.py | Şifre oluşturma ve güç değerlendirme yardımcıları.
ui\performance.py | Şeffaf sinyal performans defteri (R çarpanı).
ui\performance_export.py | PERFORMANS PANOSU DIŞA AKTARMA — her Pazar 23:00, haftalık özeti CSV'ye ekle.
ui\pnl_tracker.py | 15 dakikalık net kâr/zarar takibi.
ui\premarket.py | Açılış öncesi hazırlık: 10:00'dan önce tüm veri ve analizleri tazeler.
ui\price_alerts.py | Kullanıcı tanımlı fiyat seviyesi alarmları (kurgusal / bilgilendirme amaçlı).
ui\quant_lab.py | Kantitatif araştırma laboratuvarı — gerçek veri, komisyon, iç/dış örneklem.
ui\quick_profit.py | SÜREKLİ KÜÇÜK KAR — Grid + DCA + Mean Reversion (EMA50'nin YANINDA).
ui\real_chart.py | Giriş ekranındaki gerçek BIST 100 mum grafiği.
ui\risk_brakes.py | GERÇEK PARA KORUMALARI — limitlerin TEK kaynağı config.yaml `guards` bloğudur.
ui\risk_engine.py | Akıllı Risk & Rejim Motoru.
ui\risk_reward.py | RİSK/GETİRİ KAPISI — stop mesafesi TP'ye göre matematiksel olarak vive olmalı.
ui\safety_guards.py | GÜVENLİK KATMANLARI — strateji değil, sadece fren ve izleme.
ui\scheduler.py | Basit zamanlayıcı: ayarlanan aralıkta otomatik piyasa taraması yapar.
ui\scientific.py | Bilimsel strateji doğrulama araçları.
ui\screener.py | Tüm BIST evreni tarayıcı (804 hisse).
ui\secret_policy.py | Anahtar döndürme politikası takibi.
ui\secrets_access.py | Gizli anahtarlara güvenli erişim.
ui\signal_display.py | Belirgin "trafik lambası" sinyal gösterimi.
ui\signal_feed.py | Canlı sinyal akışı ve değişim tabanlı bildirim.
ui\smart_basket.py | AKILLI SEPET + FUNDING RATE — 8 coin'i tarar, en yüksek skorlu olanı seçer.
ui\smart_guide.py | Akıllı rehber: piyasa rejimini sade dille yorumlar ve hangi yöntemin
ui\source_attestation.py | Kaynak doğrulama attestation'ları.
ui\strategy_mode.py | REJİME GÖRE OTOMATİK MOD — kullanıcı mod seçmez.
ui\stream.py | Canlı BIST fiyat akışı (WebSocket).
ui\style.py | Modern, hafif ve erişilebilir arayüz hareketleri.
ui\summary_report.py | Otonom sistem özet raporu — gerçek kayıtlardan üretilir.
ui\tiered_brakes.py | KADEMELİ FREN — %10'u bekleme, erken yavaşla.
ui\tp_proof.py | GERÇEK TP KANITI KİLİDİ — ilk gerçek TP satışına kadar yeni pozisyon yok.
ui\tr_journal.py | İşlem Defteri — her tarama turunda ne olduğu, neden işlem açılmadığı,
ui\tr_monitor.py | Binance TR canlı izleme katmanı.
ui\tr_runner.py | Kalıcı Binance TR kâr odaklı çalışma döngüsü.
ui\tr_scalper.py | Binance TR CANLI motor — SADECE GERÇEK PARA ve GERÇEK VERİ.
ui\tr_ui.py | Streamlit'in yerleşik İngilizce arayüz metinlerini Türkçeye çevirir.
ui\trade_engine.py | AL / BEKLE / SAT karar motoru.
ui\trade_notify.py | Otonom sistem bildirimleri — yalnızca GERÇEK olaylarda çalışır.
ui\trade_stats.py | KÂR / ZARAR İSTATİSTİĞİ — trades.csv'den GERÇEK rakam.
ui\trial_ledger.py | Kalıcı deneme defteri (append-only JSONL) ve EDGE kararı.
ui\trust_gate.py | Veri kapısı (fail-closed): karar kullanıcıya gösterilmeden önce veriyi doğrular.
ui\validation.py | Strateji doğrulama laboratuvarı (vectorbt esinli).
ui\visual.py | Görsel güven ve istatistik katmanı.
ui\vol_position.py | VOLATİLİTEYE GÖRE POZİSYON BOYUTU — ATR(14) / 30 günlük ortalama ATR.
ui\vwap_obi.py | VWAP RECLAIM + OBI — BB/RSI'YA EK sinyal (yerine geçmez).
ui\watchdog_runner.py | Watchdog sürecini kalıcı başlatır — MOTOR + SCHEDULER'ı gerçekten izler/başlatır.
ui\whale_guard.py | BALİNA / HABER KORUMASI — son 5 dakikadaki %3+ hareket -> 30 dk alım yasağı.
ui\ws_feed.py | Binance TR WEBSOCKET — hibrit canlı veri. REST polling yedek kalır.
```
<!-- ENVANTER_SONU -->
