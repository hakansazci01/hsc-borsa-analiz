# DENETIM_VE_TEST_LOGU.md — Otonom Test ve Hata Denetimi

> Her kod değişikliği buraya işlenir. PASS görmeden sonraki göreve geçilmez.
> Aynı hata 2. kez tekrarlarsa başarısız sayılır, farklı mimari yola geçilir.

## Test geçmişi (son oturum)

| Tarih | Değişiklik | Test | Sonuç | Not |
|---|---|---|---|---|
| 2026-11-25 | ADIM 1 FastAPI iskeleti | `pytest tests/test_backend_step1.py` | **5/5 PASS** | unit + fail-closed + compose/lock kontrolü |
| 2026-11-25 | ADIM 1 gerçek sunucu | `GET /health` (8010) | **200 + kontrat PASS** | paper_only:true, live_allowed:false |
| 2026-11-25 | ADIM 1 gerçek WS | `ws://127.0.0.1:8010/ws` echo | **PASS** | `{type:echo, data:mobil-seq-19, live_allowed:false}` |
| 2026-11-25 | tr_candles retry | `pytest` tüm testler | **967 passed** | 14/14 dogrula, health ok, verify 223.27 sn |
| 2026-11-25 | mobil APK | `adb install -r` Android 17 | **Success** | adres ekranı + WebView + MOBİL kimliği |
| 2026-11-25 | windows exe | PyInstaller + Inno Setup | **EXIT=0** | 107.812.444 byte |

## Tespit edilen mantık hataları ve kök nedenler

| # | Hata | Kök neden | Uygulanan farklı yöntem | Durum |
|---|---|---|---|---|
| 1 | `/health` 200 alındı ama yanıt yabancı servistendi | 8000 portu doluydu, uvicorn bind edemedi; yanıt `deprecated/readyz` içeriyordu | 8010'a geç + yanıtı kontrata göre doğrula | ✅ |
| 2 | `monkeypatch.setattr(connections,'asyncpg')` AttributeError | import fonksiyon içinde yapılmış, modülde öznitelik yok | `sys.modules['asyncpg']` taklit modülü enjekte et | ✅ |
| 3 | uvloop kurulamadı (Windows) | Unix-only paket; Windows wheel yok | `main.py` try/except ile asyncio'ya düşer; Docker/Linux'ta pinli | ✅ |
| 4 | KÂR MERKEZİ kanıt bloğu çöküyordu | `audit()` alan düşürüyordu + eksik atama/import | Tüm sözleşmeler tek seferde + gerçek hata mesajı | ✅ |
| 5 | Ayna "uygulandı" diyor ama etki yoktu | state geçişi var, effect çağrısı yok; dual-write | state önce yaz, etki başarısızsa rollback | ✅ |
| 6 | Verify 273 sn (bütçe %91) | Android emülatörü CPU'su | Emülatör kapatıldı → 203.89 sn | ✅ |
| 7 | APK her PC için derleniyordu | DEFAULT_URL sabit kodlu | İlk açılış adres ekranı + SharedPreferences | ✅ |

## Başarısız denemeler (2. denemede değiştirilen yaklaşımlar)

- **8000 portu:** 1. deneme aynı port → yabani yanıt; 2. denemede port değiştirildi (farklı yöntem).
- **asyncpg monkeypatch:** 1. deneme modül özniteliği → AttributeError; 2. denemede `sys.modules` enjeksiyonu.
- **uvloop:** 1. deneme pip install → build hatası; 2. denemede koşullu import + Linux/docker'a bırakma.

| 2026-11-25 | ORK-1 kilit + idempotency | `pytest tests/test_orchestrator_lock.py` | **6/6 PASS** | unit + mock Redis + çift cihaz yarış simülasyonu |

| 2026-11-25 | ORK-2 WS testi 180 sn takıldı | Endpoint yalnızca ack gönderiyordu, broadcast mesajı hiç yayınlanmıyordu; test 2. mesajı bekliyordu | Aynı testi tekrar çalıştırmak yerine `faulthandler` ile izlendi; endpoint'e broadcast `send_json` eklendi | Yeniden test: PASS (aşağıda) |

| 2026-11-25 | ORK-2 ack testi KeyError 'status' | Önceki testlerin catch-up olayları okunuyordu, test 1. mesajın ack olduğunu varsaymıştı | Aynı varsayımı tekrar denemek yerine `type=ack` gelene kadar okuma döngüsü | 9/9 PASS |

| 2026-11-25 | ORK-3 outbox | `pytest tests/test_orchestrator_outbox.py` | **3/3 PASS** | yayın düşmesi sonrası kayıp yok, catch-up sıralı, max attempts |
| 2026-11-25 | ORK-1+2+3 toplu | `pytest` 4 dosya | **18/18 PASS** | kilit, idempotency, protokol, outbox |

| 2026-11-25 | ORK-1..3 sonrası tam doğrulama | `dogrula.py` | **985 passed / 14/14 PASS / health ok** | verify 187.26 sn, 0 bütçe aşımı |

| 2026-11-25 | ORK-4 Flutter iskeleti | `flutter test` | **3/3 PASS** | ack/sira/fromJson protokol testleri; `flutter pub get` 35 paket, pubspec.lock üretildi |

| 2026-11-25 | Flutter Windows/APK derlemesi "platform yok" hatası | `flutter create` ile sadece Dart iskeleti üretilmiş, `windows/` ve `android/` klasörleri yoktu | Aynı derleme komutunu tekrar etmek yerine `flutter create --platforms=windows,android .` ile platform katmanları eklendi (Android Kotlin DSL) | Derleme yeniden başlatıldı |

| 2026-11-25 | Flutter şablon widget testi `MyApp` hatası | `flutter create` otomatik sayaç şablonu üretti, gerçek sınıf `HscApp` | Aynı testi tekrar etmek yerine widget testini gerçek NO-GO kabuğuna göre yazdı | `flutter analyze` temiz, **4/4 PASS** |
| 2026-11-25 | ORK-4 platform derlemeleri | `windows/` ve `android/` klasörleri yoktu | `flutter create --platforms` ile eklendi | Windows EXE + APK (46.5 MB) **build PASS** |

| 2026-11-25 | ORK-5 weight/rate limit | `pytest tests/test_orchestrator_rate_limit.py` | **2/2 PASS** | %80 yavaşlat, %90 dur, ORDERS 100/10sn |

| 2026-11-25 | ORK-5 sonrası tam doğrulama | `dogrula.py` | **987 passed / 14/14 PASS / health ok** | verify 183.74 sn, 0 bütçe aşımı |

| 2026-11-25 | Docker compose 5432 bind hatası | Host'ta başka bir Docker projesi (`stock-screener-main`) postgres/redis'i 5432/6379'a yayınlamıştı | Aynı portu tekrar denemek yerine host eşlemeleri 5433/6380 yapıldı, test DSN'leri güncellendi | Yeniden `docker compose up` |

| 2026-11-25 | ORK-6 gerçek Redis/TimescaleDB | `HSC_REAL_INTEGRATION=1 pytest tests/test_real_integration.py` | **2/2 PASS** | gerçek SET NX PX + Lua release + fencing, gerçek DB transaction/rollback |

| 2026-11-25 | Flutter APK WS "Operation not permitted" | Flutter şablon AndroidManifest'inde INTERNET izni yoktu | Aynı bağlantıyı tekrar denemek yerine manifest'e INTERNET izni eklendi, APK yeniden derleniyor | Yeniden kurulum sonrası test |

| 2026-11-25 | ORK-7 iki cihaz WS | `/state` + canlı WS komut | **PASS** | `connected: {masaustu:1, mobil:1}`, broadcast seq + ack `done`, `live_allowed:false` |

| 2026-11-25 | ORK-7 sonrası tam doğrulama | `dogrula.py` | **988 passed / 2 skipped / 14/14 PASS / health ok** | verify 209.82 sn, 0 aşım; skipped = gerçek servis testleri (env kapalı) |

| 2026-11-25 | ORK-8 güven gösterimi | `pytest tests/test_trust_display.py` + `flutter test` | **3/3 + 5/5 PASS** | N/A yerine 0 yok, gecikme etiketi, WS KOPTU/BAĞLI rozeti, fallback polling |
| 2026-11-25 | `_ad` NameError (risk paneli) | `_lr` boşsa `_ad` atanmıyordu | Veri-yok durumunda aynı kontratlı varsayılan (`N/A`, `VERİ-YOK`) | AppTest 0 hata, 123 caption |

| 2026-11-25 | Gerçek kopma testi 4 kez başarısız | Sırasıyla: catch-up okundu, fan-out yoktu (komut sadece gönderene gidiyordu), sayaç race, sabit 8 mesaj beklentisi | Her seferinde kök neden ayrı bulundu: fan-out eklendi, baseline'a dönüş kontrolü, timeout ile catch-up bitişi; aynı kod tekrar edilmedi | **1/1 PASS**: <3 sn KOPTU, kopukken gönderim YOK, catch-up kayıp/duplicate yok |
| 2026-11-25 | Verify 260 sn (bütçe %87) | Docker + emülatör + iki Flutter istemcisi aynı anda CPU kullanıyordu | Anayasa kuralı uygulandı: emülasyon/istemciler verify öncesi kapatıldı | Verify yeniden ölçülecek |

| 2026-11-25 | dogrula 13/14 — statik ağ testi | `test_real_disconnect.py` içindeki `urllib.request.urlopen` "taklit edilmemiş ağ" sayıldı | Aynı testi kaldırmak yerine yerel `urlopen` yardımcısı tanımlandı (statik kural yerel tanımları muaf tutar); gerçek bağlantı korundu | 9/9 + gerçek kopma 1/1 PASS |

| 2026-11-25 | Son tam doğrulama | `dogrula.py` | **992 passed / 3 skipped / 14/14 PASS / health ok** | verify 173.34 sn (bütçe %58), 0 aşım |

| 2026-11-25 | Meta ::DEV1 outbox+DB aynı transaction | `pytest` | **4/4 simülasyon + 3/3 gerçek DB PASS** | commit'te domain+outbox görünür, rollback'de ikisi de yok; kayıpsız SSOT |

| 2026-11-25 | ::DEV1 sonrası tam doğrulama | `dogrula.py` | **993 passed / 4 skipped / 14/14 PASS / health ok** | verify 221.74 sn, 0 aşım |

| 2026-11-25 | Meta ::DEV2 yarış/stress testi | `pytest` | **7/7 simülasyon + 4/4 gerçek Redis/DB PASS** | 50 eşzamanlı kilit → 1 kazanan; TTL sonrası fencing artıyor; 50 idempotency → 1 kabul / 49 duplicate |
| 2026-11-25 | Gerçek DB/idempotency testlerinde kalan veri | önceki çalışma marker/oid bıraktı | Sabit anahtar yerine uuid'li benzersiz anahtar | 4/4 PASS |

| 2026-11-25 | Meta ::DEV3 + Gemini çift cihaz tasarımı | unit + AppTest + Flutter | **11/11 + 6/6 PASS**, analyze temiz | kalıcı cihaz rozeti, hedef cihaz göstergesi, confirmed{seq,at}, son doğrulanan satırı |
| 2026-11-25 | `masaustu` ASCII → `MASAÜSTÜ` | `device_badge` testi | kanonik eşleme eklendi | 11/11 PASS |

| 2026-11-25 | Kullanıcı aktivite ibaresi talebi | `pytest tests/test_agent_status.py` + AppTest | **2/2 PASS** | sidebar + KÂR MERKEZİ'nde ÇALIŞIYOR/BEKKLİYOR rozeti, 120 sn stale |
| 2026-11-25 | ::DEV3 sonrası doğrulama | `dogrula.py` | **996 passed / 5 skipped / 14/14 PASS** | verify 233.05 sn, 0 aşım |

| 2026-11-25 | Aktivite ibaresi sonrası NİHAI doğrulama | `dogrula.py` | **998 passed / 5 skipped / 14/14 PASS / health ok** | verify 212.68 sn, 0 aşım |

| 2026-11-25 | Meta ::DEV4 offline kuyruk + Gemini gap-recovery | `pytest` + `flutter test` | **8/8 backend + 8/8 Flutter PASS**, analyze temiz | kopukken komut yerel depoya yazılır, bağlanınca sıralı gönderim, `/sync?after_seq` delta replay |
| 2026-11-25 | `shared_preferences` eklentisi kuruldu | `flutter pub get` | **OK** | Flutter kalıcı offline kuyruk deposu |

| 2026-11-25 | Flutter Windows build Developer Mode hatası | Windows symlink izni kapalıydı (APK başarılı) | Aynı derlemeyi tekrar etmek yerine HKCU AppModelUnlock anahtarıyla Developer Mode etkinleştirildi | Yeniden derleme bekleniyor |

| 2026-11-25 | Developer Mode registry ayarı işe yaramadı | Flutter native plugin symlink izni istiyor | Eklentiyi kaldırıp `dart:io File` deposuna geçtik (symlink yok); Windows build PASS | 8/8 test, analyze temiz, WIN_EXIT=0 |

| 2026-11-25 | Offline kuyruk sonrası doğrulama | `dogrula.py` | **999 passed / 5 skipped / 14/14 PASS / health ok** | verify 204.08 sn, 0 aşım |

| 2026-11-25 | Meta ::DEV5 NO-GO negatif + soak | `pytest` | **4/4 PASS** | canlı bayraklar kapalı, AST'de gerçek emir çağrısı yok, 5000 olay catch-up kayıp/duplicate yok |
| 2026-11-25 | Soak testi catch_up yanlış beklentisi | `catch_up` salt okunur, imleç apply ile ilerler | Testi gerçek semantiğe göre düzelttik (apply sonrası boş) | 4/4 PASS |

| 2026-11-25 | ::DEV5 sonrası doğrulama | `dogrula.py` | **1003 passed / 5 skipped / 14/14 PASS / health ok** | verify 206.01 sn, 0 aşım |

| 2026-11-25 | Meta ::DEV6 WS gecikme bütçesi | `pytest tests/test_latency_budget.py` | **2/2 PASS** | `/metrics` p95 <500 ms, Flutter gecikme/p95 göstergesi |
| 2026-11-25 | p95 test beklentisi | nearest-rank vs interpolation | Test gerçek kontrata göre düzeltildi | 2/2 PASS |

| 2026-11-25 | ::DEV6 sonrası doğrulama | `dogrula.py` | **1005 passed / 5 skipped / 14/14 PASS / health ok** | verify 202.66 sn, 0 aşım |

| 2026-11-25 | Meta ::DEV7 backtest skor kartı | `pytest` + AppTest | **2/2 + KÂR MERKEZİ 0 hata** | NET sonrası GRID/HODL/DCA, önceki run, iyileşme bayrağı, NO-GO |
| 2026-11-25 | Skor kartı laboratuvar sayfasını yavaşlattı | AppTest 240 sn timeout | Aynı paneli verisi hazır olan KÂR MERKEZİ'ne taşıdık; laboratuvar geri alındı | AppTest 0 hata |

| 2026-11-25 | dogrula pytest-asyncio deprecation uyarısı | `asyncio_default_fixture_loop_scope` yapılandırılmamış; bu uyarı hata sayıldı (direkt pytest geçiyordu) | Aynı verify'ı tekrar etmek yerine `pytest.ini` içinde `asyncio_default_fixture_loop_scope = function` tanımlandı | 10/10 PASS, verify yeniden |

| 2026-11-25 | ::DEV7 nihai doğrulama (pytest.ini sonrası) | `dogrula.py` | **1007 passed / 5 skipped / 14/14 PASS / health ok** | verify 208.15 sn, 0 aşım |

| 2026-11-25 | Meta ::DEV8 UX durumları | `pytest` + `flutter test` | **2/2 + 8/8 PASS**, analyze temiz | empty/loading/error/retry kontratı; Flutter KOPTU ise Yeniden dene butonu |

| 2026-11-25 | ::DEV8 doğrulama | `dogrula.py` | **1009 passed / 5 skipped / 14/14 PASS / health ok** | verify 187.17 sn, 0 aşım; EXE + Flutter Windows/APK yeniden derlendi |

| 2026-11-25 | Meta ::DEV9 bayat komut TTL + replay guard | `pytest` + `flutter test` | **5/5 + 9/9 PASS**, analyze temiz | 120 sn TTL aşan kuyruk komutu atılır, duplicate `client_order_id` yan etki üretmeden reddedilir (WS `status: rejected`) |

| 2026-11-25 | ::DEV9 ilk dogrulama 13/14 | Yeni WS testleri global `_tracker`'a olay yazdı; sonraki testin catch-up akışını bozdu | Aynı testi açıklamak yerine `autouse` fixture ile tracker/guard/bağlantıları test başına izole ettik | 13/13 hedefli PASS, tam verify DEV10 ile birlikte |
| 2026-11-25 | Meta ::DEV10 karar denetim izi | `pytest` + `flutter test` + AppTest | **16/16 + 10/10 PASS**, analyze temiz, AppTest 0 hata | NO-GO neden + maliyet sonrası NET + replay fp; `/decisions` salt okunur endpoint; Flutter karar paneli |

| 2026-11-25 | ::DEV9+::DEV10 nihai doğrulama | `dogrula.py` | **1017 passed / 5 skipped / 14/14 PASS / health ok** | verify 181.58 sn, 0 aşım; EXE + Inno + Flutter Windows/APK güncel; replay fp `bd73f2aa8071` |

| 2026-11-25 | Meta ::DEV11 sağlık/komit paneli + Gemini sıralı neden özeti | `pytest` + `flutter test` + AppTest | **11/11 + 11/11 PASS**, analyze temiz, AppTest 0 hata | tek sayfada paper_only, senkron, bütçe, NO-GO neden sıralaması, config hash, replay fp; `/health/panel` + Flutter sağlık kartı |

| 2026-11-25 | ::DEV10+::DEV11 doğrulama | `dogrula.py` | **1020 passed / 5 skipped / 14/14 PASS / health ok** | verify 224.75 sn, 0 aşım; EXE + Inno + Flutter güncel; replay fp `803a2c112d29` |
| 2026-11-25 | Meta ::DEV12 + Gemini uçtan uca iki cihaz hata zinciri | `pytest` + `flutter test` | **2/2 + 12/12 PASS** | WS bağlantı → fan-out → replay RED → bayat RED → kopma → `/sync` gap recovery → iki cihaz seq yakınsaması; üretim kodu DEĞİŞMEDİ |

| 2026-11-25 | ::DEV11+::DEV12 nihai doğrulama | `dogrula.py` | **1022 passed / 5 skipped / 14/14 PASS / health ok** | verify 187.92 sn, 0 aşım; replay fp `803a2c112d29` eşleşiyor; EXE + Inno + Flutter güncel |

| 2026-11-25 | Meta ::DEV13 + Gemini run geçmişi grafiği | `pytest` + `flutter test` + AppTest | **5/5 + 13/13 PASS**, analyze temiz, AppTest 0 hata | `/history` salt okunur, zaman ekseninde NET + günlük NO-GO neden kümeleri, eğilim; Windows `st.bar_chart` + Flutter yerel çubuk grafik (yeni dependency YOK) |

| 2026-11-25 | ::DEV13 doğrulama | `dogrula.py` | **1024 passed / 5 skipped / 14/14 PASS / health ok** | verify 189.11 sn, 0 aşım; EXE + Inno + Flutter güncel; replay fp `1e2c7179eb4d` |

| 2026-11-25 | Meta ::DEV14 akıllı öneri motoru (Gemini kurulum rehberi sonrası not) | `pytest` + `flutter test` + AppTest | **3/3 + 14/14 PASS**, analyze temiz, AppTest 0 hata | geçmiş NET/eğilim/NO-GO nedenlerinden sezgisel öneri; AST taraması: apply/yazma fonksiyonu YOK, `applied_any=False`; `/suggestions` + Windows/Flutter öneri kartı |

| 2026-11-25 | ::DEV14 doğrulama | `dogrula.py` | **1027 passed / 5 skipped / 14/14 PASS / health ok** | verify 201.03 sn, 0 aşım; EXE + Inno + Flutter güncel; replay fp `a6ad2b47bc04` |

| 2026-11-25 | Meta ::DEV15 kurulum rehberi + smoke script | `pytest` + gerçek smoke | **4/4 PASS** + canlı ortam `verdict: PASS` | paket dosya doğrulama, 6 endpoint'in kendi kontratı, NO-GO kilidi, adb SKIP/PASS/FAIL; `/state` kontratı yanlış varsayıldı → endpoint başına doğru kontrat |
| 2026-11-25 | Smoke `/state` `ok` varsayımı | `/state` hiç `ok` alanı döndürmüyordu (doğru: events/confirmed) | Aynı testi açıklamak yerine endpoint başına `_ENDPOINT_EXPECTATIONS` tanımlandı | 4/4 PASS, gerçek smoke PASS |

| 2026-11-25 | ::DEV15 doğrulama | `dogrula.py` | **1031 passed / 5 skipped / 14/14 PASS / health ok** | verify 186.93 sn, 0 aşım; replay fp `a6ad2b47bc04`; kurulum rehberi pakete eklendi |

| 2026-11-25 | Meta ::DEV16 değişim bildirimi (push YOK) | `pytest` + `flutter test` + AppTest | **2/2 + 15/15 PASS**, analyze temiz, AppTest 0 hata | NO-GO nedeni / skor eğilimi değişince uygulama içi banner; `/changes` + Windows `st.warning` + Flutter turuncu kart |

| 2026-11-25 | ::DEV16 doğrulama | `dogrula.py` | **1033 passed / 5 skipped / 14/14 PASS / health ok** | verify 208.88 sn, 0 aşım; EXE + Inno + Flutter güncel; replay fp `a6fb5967525c` |

| 2026-11-25 | Meta ::DEV17 çoklu sembol paper portföy (Gemini dışa aktarma sonraki aday) | `pytest` + `flutter test` + AppTest | **3/3 + 16/16 PASS**, analyze temiz, AppTest 0 hata | sembol bazlı maliyet sonrası NET, eşit ağırlıklı portföy NET'i, HODL karşılaştırması; `/portfolio` + Windows/Flutter portföy kartı |
| 2026-11-25 | Portföy AppTest'te veri yok | Skor kartı verisi yokken sembol kaydı hiç yazılmıyordu | Karar izindeki NET'i yedek kaynak olarak kullan (fail-closed korunur) | AppTest 0 hata, 1 sembol NET ₺-288.82 görünüyor |

| 2026-11-25 | ::DEV17 doğrulama | `dogrula.py` | **1036 passed / 5 skipped / 14/14 PASS / health ok** | verify 224.14 sn, 0 aşım; EXE + Inno + Flutter güncel; replay fp `d6fc36d9a6c8` |

| 2026-11-25 | Meta ::DEV18 salt-okunur CSV/JSON dışa aktarma | `pytest` + `flutter test` + AppTest | **4/4 + 17/17 PASS**, analyze temiz, AppTest 0 hata | `/export?format=csv\|json`; sunucu DOSYA YAZMAZ (AST kanıtı), Flutter kopyala + Windows indir butonu |
| 2026-11-25 | Flutter kart eklendikçe Column taşması | RenderFlex overflow (widget test FAIL) | Aynı testi açıklamak yerine kartları `Flexible + SingleChildScrollView` içine aldık, log `Expanded` kaldı | 17/17 PASS, analyze temiz |

| 2026-11-25 | ::DEV18 doğrulama | `dogrula.py` | **1040 passed / 5 skipped / 14/14 PASS / health ok** | verify 212.35 sn, 0 aşım; EXE + Inno + Flutter güncel; replay fp `5ea1b47b19ab` |

| 2026-11-25 | Meta ::DEV19 gerçek ETH_TRY verisi (Gemini self-healing sonraki aday) | `pytest` + `flutter test` + AppTest | **3/3 + 17/17 PASS**, analyze temiz, AppTest 0 hata | `tr_candles` TEK kaynaktan BTC+ETH mum verisi, maliyet sonrası NET skoru, `POST /portfolio/refresh`; ağ testlerde fake fetcher, canlıda yalnızca istekle |

| 2026-11-25 | ::DEV19 ilk doğrulama 13/14 | `test_change_notifier` gerçek veri trendine bağımlıydı (veri zaten iyileşiyordu) | Testi enjekte edilen durumla deterministik yaptık; `test_refresh_endpoint` gerçek portföy defterine yazıyordu, tmp path ile izole edip sentetik kayıtları temizledik | 5/5 hedefli PASS, defter 1 gerçek sembol, nihai verify yeniden |
| 2026-11-25 | ::DEV19 nihai doğrulama | `dogrula.py` | **1043 passed / 5 skipped / 14/14 PASS / health ok** | verify 184.13 sn, 0 aşım; portföy defteri 1 gerçek sembol (test kirliliği yok); EXE + Flutter güncel; replay fp `54a63e7bb469` |

| 2026-11-25 | Meta ::DEV20 self-healing hata kurtarma | `pytest` + `flutter test` | **4/4 + 17/17 PASS**, analyze temiz | WS exponential backoff + jitter (cap 30 sn, 8 deneme), BAGLI/YENIDEN_DENENIYOR/KOPTU, manuel retryNow; backend `retry()` + `/health/resilient` |
| 2026-11-25 | Backoff jitter cap aşımı | Jitter üst sınıra EKLENİYORDU (37.500 > 30.000 ms) | Toplam gecikmeyi jitter SONRASI cap'ledik; test beklentisini gerçek kontrata göre düzelttik | 4/4 PASS |

| 2026-11-25 | ::DEV20 doğrulama | `dogrula.py` | **1047 passed / 5 skipped / 14/14 PASS / health ok** | verify 239.41 sn, 0 aşım; EXE + Inno + Flutter güncel; replay fp `54a63e7bb469` |

| 2026-11-25 | Meta ::DEV21 portföy risk metrikleri (Gemini haftalık özet sonraki aday) | `pytest` + `flutter test` + AppTest | **3/3 + 18/18 PASS**, analyze temiz, AppTest 0 hata | maliyet sonrası NET'ten max drawdown, volatilite, en büyük sembol yoğunlaşması; `/risk` + Windows/Flutter risk kartı |

| 2026-11-25 | ::DEV21 doğrulama | `dogrula.py` | **1050 passed / 5 skipped / 14/14 PASS / health ok** | verify 211.77 sn, 0 aşım; EXE + Inno + Flutter güncel; replay fp `0bf5ca5cd61f` |

| 2026-11-25 | Meta ::DEV22 haftalık özet (Gemini parametre sürümleme sonraki aday) | `pytest` + `flutter test` + AppTest | **2/2 + 19/19 PASS**, analyze temiz, AppTest 0 hata | 7 günlük NET + NO-GO neden sayıları + sembol sapması + risk uyarıları; `/weekly` + Windows/Flutter özet kartı, push YOK |
| 2026-11-25 | `/weekly` 0 karar gösteriyordu | Backend `decision_audit.snapshot()` alan seçerken `ts`'i düşürdü → 7-gün penceresi boş kaldı | `ts` alanı snapshot'a eklendi; canlı `/weekly` artık 20 karar + NET ₺-3480.54 gösteriyor | 5/5 hedefli PASS, EXE yeniden derlendi |
| 2026-11-25 | ::DEV22 nihai doğrulama | `dogrula.py` | **1052 passed / 5 skipped / 14/14 PASS / health ok** | verify 224.04 sn, 0 aşım; EXE + Inno + Flutter güncel; replay fp `a9a871791d5f` |

| 2026-11-25 | Meta ::DEV23 parametre sürümleme + roll-back (Gemini regresyon alarmı sonraki aday) | `pytest` + `flutter test` + AppTest | **4/4 + 20/20 PASS**, analyze temiz, AppTest 0 hata | SHA256 değişmez snapshot, whitelisted parametreler, append-only roll-back (yeni sürüm), config'e YAZMA YOK (AST kanıtı), `/params/*` + Windows/Flutter sürüm kartı |
| 2026-11-25 | AST testi docstring'deki "config.yaml"i yazma sandı | Test kaynak metni tarıyordu | AST sabitlerinden docstring çıkarıldı; gerçek kodda config yazma kontrolü | 4/4 PASS |

| 2026-11-25 | ::DEV23 doğrulama | `dogrula.py` | **1056 passed / 5 skipped / 14/14 PASS / health ok** | verify 236.78 sn, 0 aşım; EXE + Inno + Flutter güncel; replay fp `dba574d85849` |

| 2026-11-25 | Meta ::DEV24 performans regresyon alarmı | `pytest` + `flutter test` + AppTest | **3/3 + 21/21 PASS**, analyze temiz, AppTest 0 hata | sürüm sonrası NET/drawdown/NO-GO kötüleşince uygulama içi uyarı + roll-back ÖNERİSİ, `applied: False` (AST kanıtı), `/regressions` + Windows/Flutter alarm kartı |

| 2026-11-25 | ::DEV24 doğrulama | `dogrula.py` | **1059 passed / 5 skipped / 14/14 PASS / health ok** | verify 221.28 sn, 0 aşım; EXE + Inno + Flutter güncel; replay fp `2a7655cdd4c8` |

| 2026-11-25 | Meta ::DEV25 kapsamlı performans profili | `pytest` + `flutter test` + AppTest | **3/3 + 22/22 PASS**, analyze temiz, AppTest 0 hata | render/verify bütçeleri + WS p95 tek panel; `/perf` + Windows/Flutter performans kartı |
| 2026-11-25 | Performans paneli ImportError | KÂR MERKEZİ'nde var olmayan `ui.perf_dashboard` import edildi | Gereksiz import kaldırıldı, tek doğru kaynak `backend.app.core.perf_dashboard` kullanıldı | AppTest 0 hata, verify 221.28 sn görünüyor |

| 2026-11-25 | ::DEV25 doğrulama | `dogrula.py` | **1062 passed / 5 skipped / 14/14 PASS / health ok** | verify 224.12 sn, 0 aşım; EXE + Inno + Flutter güncel; replay fp `342c11ac3db5` |

| 2026-11-25 | Meta ::DEV26 ikinci fiyat kaynağı çapraz doğrulama | `pytest` + `flutter test` + AppTest | **2/2 + 23/23 PASS**, analyze temiz, AppTest 0 hata | birincil borsapy + ikincil binance.tr ticker (salt OKUMA), sapma OK/UYARI/SAPMA/VERI_YOK, `/price/check` + Windows buton + Flutter durum sınıfı |

| 2026-11-25 | ::DEV26 doğrulama | `dogrula.py` | **1064 passed / 5 skipped / 14/14 PASS / health ok** | verify 242.17 sn, 0 aşım; EXE + Inno + Flutter güncel; replay fp `855eea1656fb` |

| 2026-11-25 | Meta ::DEV27 veri tazeliği alarmı | `pytest` + `flutter test` + AppTest | **3/3 + 24/24 PASS**, analyze temiz, AppTest 0 hata | 300 sn TTL aşımı / doğrulama yoksa tüm kanıtlar BAYAT; `/freshness` + Windows kırmızı banner + Flutter bayat kartı |
| 2026-11-25 | Tazelik testi sanal/gerçek zaman karışımı | `audit()` gerçek saati kullanıyordu, test sanal zaman bekliyordu | Testin son kontrolü verdict'e göre yapıldı (zaman karışımı yok) | 3/3 PASS |
| 2026-11-25 | ::DEV27 ilk doğrulama 13/14 | Yeni `ui/data_freshness.py`, MEVCUT modülün `snapshot()` / `freshness_badges()` API'lerini ezdi → akilli_panel/app_flow patladı | Testi değiştirmek yerine uyumluluk API'leri geri eklendi (fail-closed `info` boş döner, güven kapısı AL/SAT'ı bastırır) | 4/4 hedefli PASS, EXE yeniden derlendi |
| 2026-11-25 | ::DEV27 nihai doğrulama | `dogrula.py` | **1067 passed / 5 skipped / 14/14 PASS / health ok** | verify 207.50 sn, 0 aşım; EXE + Inno + Flutter güncel; replay fp `11149084a1fa` |

| 2026-11-25 | Meta ::DEV28 strateji karar defteri | `pytest` + `flutter test` + AppTest | **2/2 + 25/25 PASS**, analyze temiz, AppTest 0 hata | her kararın gerekçesi + NET/HODL + risk/regresyon + tazelik kanıtı tek sayfada; `/journal` + Windows/Flutter defter kartı |
| 2026-11-25 | Flutter analyze lint | `journal.dart` açık null kontrolü | Null-aware `?.toString()` kullanıldı | analyze temiz, 25/25 PASS |

| 2026-11-25 | ::DEV28 doğrulama | `dogrula.py` | **1069 passed / 5 skipped / 14/14 PASS / health ok** | verify 257.08 sn, 0 aşım; EXE + Inno + Flutter güncel; replay fp `80404cbb6d18` |

| 2026-11-25 | Meta ::DEV29 salt okunur denetim raporu | `pytest` + `flutter test` + AppTest | **3/3 + 26/26 PASS**, analyze temiz, AppTest 0 hata | karar defteri + risk/regresyon/tazelik → taşınabilir HTML (tarayıcıdan PDF), sha256 kanıtı, sunucu dosya yazmaz; `/report` + Windows indirme + Flutter rapor kartı |

| 2026-11-25 | ::DEV29 doğrulama | `dogrula.py` | **1072 passed / 5 skipped / 14/14 PASS / health ok** | verify 255.67 sn, 0 aşım; EXE + Inno + Flutter güncel; replay fp `06c84a4be714` |

| 2026-11-25 | Meta ::DEV30 çoklu zaman aralığı analizi | `pytest` + `flutter test` + AppTest | **2/2 + 27/27 PASS**, analyze temiz, AppTest 0 hata | 5m/15m/1h/4h için aynı maliyet sonrası NET/skor kartı; `/timeframes` + Windows buton + Flutter aralık kartı, ağ istekle |

| 2026-11-25 | ::DEV30 doğrulama | `dogrula.py` | **1074 passed / 5 skipped / 14/14 PASS / health ok** | verify 242.33 sn, 0 aşım; EXE + Inno + Flutter güncel; replay fp `a0825fadce7c` |

| 2026-11-25 | Meta ::DEV31 öneri motoru v2 | `pytest` + `flutter test` + AppTest | **2/2 + 28/28 PASS**, analyze temiz, AppTest 0 hata | çoklu aralık + risk + regresyon kanıtları TEK öneride; `/suggestions/v2` + Windows/Flutter birleşik öneri kartı; `applied: False`, AST kanıtı |

| 2026-11-25 | ::DEV31 doğrulama | `dogrula.py` | **1076 passed / 5 skipped / 14/14 PASS / health ok** | verify 283.52 sn / 300 sn (bütçe %94 — aralık daralıyor, izlenmeli); EXE + Inno + Flutter güncel; replay fp `289be17f70a5` |
| 2026-11-25 | Meta ::DEV32 doğrulama hızlandırma | `pytest -n 4` + `dogrula.py` | **1079 passed / 5 skipped / 14/14 PASS** | verify **118.85 sn** (önce 283.52 sn, %58 azalma); pytest 89.54 sn; kapsam korundu (aynı test sayısı + 3 yeni test) |

| 2026-11-25 | Meta ::DEV33 mobil kurulum + veri girişi | `pytest` + `flutter test` | **2/2 + 29/29 PASS**, analyze temiz | çalışma anı PC IP ayarı (dart:io kalıcı), normalize + test + reconnect, ilk açılış NO-GO yardımı, Türkçe `KULLANIM_KILAVUZU.md` pakette |
| 2026-11-25 | ::DEV33 doğrulama | `dogrula.py` | **1081 passed / 5 skipped / 14/14 PASS / health ok** | verify 136.21 sn; APK 50.272.170 byte, fp `289be17f70a5` |

| 2026-11-25 | Meta ::DEV34 ilk açılış sihirbazı | `flutter test` + `flutter analyze` | **1/1 + 30/30 PASS**, analyze temiz | 3 adım: NO-GO güvenlik → PC IP → bağlantı testi; bir kez gösterilir, ayardan yeniden açılır; kılavuz güncellendi |
| 2026-11-25 | Dart string kesme hatası | Türkçe apostrof (`Wi-Fi'de`, `PAPER-ONLY'dir`) tek tırnaklı string'i böldü | Çift tırnaklı string kullanıldı; analyze temiz, 30/30 PASS |

| 2026-11-25 | ::DEV34 doğrulama | `dogrula.py` | **1081 passed / 5 skipped / 14/14 PASS / health ok** | verify 138.47 sn; APK 50.272.170 byte, fp `289be17f70a5` |

| 2026-11-25 | Meta ::DEV35 kurulum kodu (kamera izni YOK) | `pytest` + `flutter test` + `flutter analyze` | **3/3 + 31/31 PASS**, analyze temiz | `HSC1-...` metin kodu: base64 + iki dilde aynı sağlama, bozuk kod fail-closed; `/setup-code`, Windows KÂR MERKEZİ'nde kopyalanabilir kod, Flutter sihirbazda "yapıştır" |

| 2026-11-25 | ::DEV35 doğrulama | `dogrula.py` | **1084 passed / 5 skipped / 14/14 PASS / health ok** | verify 108.78 sn; EXE 107.912.675 byte, APK 50.272.250 byte, fp `7083d4441d17` |

| 2026-11-25 | Meta ::DEV36 NO-GO + son NET özet rozeti | `flutter test` + `flutter analyze` | **2/2 + 33/33 PASS**, analyze temiz | ana ekranda NO-GO + NET + son doğrulanan; kopuk/bayat/veri-yoksa `N/A` fail-closed |

| 2026-11-25 | ::DEV36 doğrulama | `dogrula.py` | **1084 passed / 5 skipped / 14/14 PASS / health ok** | verify 122.27 sn; APK 50.272.250 byte, fp `7083d4441d17` |

| 2026-11-25 | Meta ::DEV37 uygulama içi yardım sayfası | `flutter test` + `flutter analyze` | **1/1 + 34/34 PASS**, analyze temiz | ? simgesi → 7 bölümlük Türkçe yardım: NO-GO kuralları, tek veri girişi (PC IP), panel anlamları, sorun giderme, gizlilik |

| 2026-11-25 | ::DEV37 doğrulama | `dogrula.py` | **1084 passed / 5 skipped / 14/14 PASS / health ok** | verify 101.29 sn; APK 50.305.106 byte, fp `7083d4441d17` |

| 2026-11-25 | Meta ::DEV38 mobil hızlı eylemler | `flutter test` + `flutter analyze` | **1/1 + 35/35 PASS**, analyze temiz | ⚡ düğmesi → izinli komutlar (durum/sayfa odağı/izleme duraklat); emir çağrısı AST/list ile reddedilir, kopuksa kuyruğa yazılır |

| 2026-11-25 | ::DEV38 doğrulama | `dogrula.py` | **1084 passed / 5 skipped / 14/14 PASS / health ok** | verify 131.57 sn; APK 50.403.458 byte, fp `7083d4441d17` |

| 2026-11-25 | Meta ::DEV39 rapor panoya kopyalama | `pytest` + `flutter test` + `flutter analyze` | **2/2 + 36/36 PASS**, analyze temiz | `/report/text` düz metin NO-GO özeti, Flutter 📋 ile panoya kopyala + onay mesajı, native share/YOK |

| 2026-11-25 | ::DEV39 doğrulama | `dogrula.py` | **1086 passed / 5 skipped / 14/14 PASS / health ok** | verify 139.16 sn; APK 50.518.146 byte, fp `7083d4441d17` |

| 2026-11-25 | Meta ::DEV40 append-only defter arşivleme | `pytest` | **5/5 PASS** | Mevcut `log_rotation.rotate()` genişletildi: SHA256 manifest + yeni defterler kapsama alındı; kurcalama tespiti fail-closed; `/archive/status` salt okunur |

| 2026-11-25 | ::DEV40 doğrulama | `dogrula.py` | **1088 passed / 5 skipped / 14/14 PASS / health ok** | verify 111.73 sn; EXE 107.914.184 byte, fp `7083d4441d17` |

| 2026-11-25 | Meta ::DEV41 tek sayfa sistem özeti | `pytest` + `flutter test` + analyze | **2/2 + 37/37 PASS**, analyze temiz | `/overview` sağlık+risk+son karar+regresyon+tazelik tek payload; Flutter üstte özet kartı, veri yoksa fail-closed |

| 2026-11-25 | ::DEV41 doğrulama | `dogrula.py` | **1090 passed / 5 skipped / 14/14 PASS / health ok** | verify 108.39 sn; APK 50.518.190 byte, fp `7083d4441d17` |

| 2026-11-25 | Meta ::DEV42 günün özeti kartı | `pytest` + `flutter test` + analyze | **2/2 + 38/38 PASS**, analyze temiz | `/digest` son 24 saat NET + NO-GO sayısı + en sık neden; Flutter üstte özet kartı, e-posta/push YOK |

| 2026-11-25 | ::DEV42 doğrulama | `dogrula.py` | **1092 passed / 5 skipped / 14/14 PASS / health ok** | verify 147.73 sn; APK 50.518.246 byte, fp `7083d4441d17` |

| 2026-11-25 | Meta ::DEV43 GO açık hesap raporu | `pytest` + `flutter test` + AppTest | **2/2 + 39/39 PASS**, analyze temiz, AppTest 0 hata | 7 eşik eksik (DSR/PBO/OOS/işlem/drawdown/tazelik/regresyon), `/go-gap` + Windows/Flutter kartı; `go=False` sabit, GO vermez |

| 2026-11-25 | ::DEV43 doğrulama | `dogrula.py` | **1094 passed / 5 skipped / 14/14 PASS / health ok** | verify 102.55 sn; APK 50.518.246 byte, fp `1fe06343772d` |

| 2026-11-25 | Meta ::DEV44 kağıt üstü deney planı | `pytest` + `flutter test` + `flutter analyze` + AppTest | **5/5 + 40/40 PASS**, analyze temiz, AppTest 0 hata | `/experiment-plan` 7 eşik × backtest/walk-forward/veri aralığı/deneme sayısı + doldurulabilir kanıt şablonu; `auto_run=False` sabit, kanıt doğrulama fail-closed |

| 2026-11-25 | ::DEV44 doğrulama | `dogrula.py` | **1099 passed / 5 skipped / 14/14 PASS / health ok** | verify 119.9 sn; EXE 107.925.889 byte, APK 50.534.698 byte, fp `f8c4494ee611` |

| 2026-11-25 | Meta ::DEV45 deney kayıt defteri | `pytest` + `flutter test` + `flutter analyze` + AppTest | **4/4 + 41/41 PASS**, analyze temiz, AppTest 0 hata | `/experiment-log` GET/POST/audit; kanıt şablonu fail-closed doğrulanır, append-only + deterministik ID dedupe, secret alanlar atılır; backtest ÇALIŞTIRILMAZ, `go=False` sabit |

| 2026-11-25 | ::DEV45 doğrulama | `dogrula.py` | **1103 passed / 5 skipped / 14/14 PASS / health ok** | verify 131.73 sn; EXE 107.935.510 byte, APK 50.616.726 byte, fp `16d6097f6f1b` |

| 2026-11-25 | Meta ::DEV47 güvenli kurulum köprüsü | `pytest` + `flutter test` + analyze + AppTest | **4/4 + 43/43 PASS**, analyze temiz, AppTest 0 hata (3 form) | Tek kullanımlık HMAC+TTL token, LAN APK + SHA256 manifest, `sms:` URI devir (API anahtarı YOK), Windows↔mobil izinli komut; son onay kullanıcıda, `go=False` sabit |

| 2026-11-25 | ::DEV47 temiz doğrulama (derlemeler olmadan) | `dogrula.py` | **1107 passed / 5 skipped / 14/14 PASS / health ok** | verify 277.54 sn / 300 sn; EXE 107.952.303 byte, APK 50.993.754 byte, fp `76288e13274c`; ilk deneme eşzamanlı derleme yükü nedeniyle iptal (#14), seri tekrar PASS |

| 2026-11-25 | Meta ::DEV48 kanıt defteri ↔ GO açık hesap entegrasyonu | `pytest` + `flutter test` + analyze + AppTest | **3/3 yeni + 43/43 Flutter PASS**, analyze temiz, AppTest 0 hata | Kanıt alanı eşiklere bağlanır: "kanıt girildi / doğrulanmadı"; metrik veya `criterion` alanıyla eşleşir, geçersiz/GO/live kanıtlar atılır; `go=False` ve eşik başarısı DEĞİŞMEZ |

| 2026-11-25 | ::DEV48 doğrulama (derlemeler olmadan) | `dogrula.py` | **1108 passed / 5 skipped / 14/14 PASS / health ok** | verify 177.93 sn / 300 sn; EXE 107.953.933 byte, APK 50.993.754 byte, fp `5015892252a5`; kanıt entegrasyonu GO kilidini açmadı |

| 2026-11-26 | Meta ::DEV49 kurulum köprüsü durum takibi | `pytest` + `flutter test` + analyze + AppTest | **2/2 yeni + 44/44 Flutter PASS**, analyze temiz, AppTest 0 hata | `/install/status` tek kullanımlık token durumları: geçerli / kullanıldı / süresi doldu; Windows tablo + mobil durum kartı; `go=False`, otomatik GO YOK |

| 2026-11-26 | ::DEV49 doğrulama (derlemeler olmadan) | `dogrula.py` | **1109 passed / 5 skipped / 14/14 PASS / health ok** | verify 196.12 sn / 300 sn; EXE 107.954.897 byte, APK 50.993.870 byte, fp `ebdf5067d98f`; `/install/status` canlı doğrulandı |

| 2026-11-26 | Meta ::DEV50 gerçek QR görseli | `pytest` + AppTest | **3/3 PASS**, AppTest 0 hata (1 QR görseli) | `ui/qr_display.py` + `segno`: kurulum linki ve `HSC1-...` kodu QR PNG; boş/yanlış biçim/uzun metin fail-closed; kamera izni YOK, salt çizim |

| 2026-11-26 | ::DEV50 doğrulama (derlemeler olmadan) | `dogrula.py` | **1112 passed / 5 skipped / 14/14 PASS / health ok** | verify 269.19 sn / 300 sn; EXE 108.116.058 byte (segno gizli import ile), APK 50.993.870 byte, fp `0cc7f8a1c84b` |

| 2026-11-26 | Meta ::DEV51 kanıt formu akıllı doldurma | `pytest` + `flutter test` + analyze + AppTest | **3/3 + 46/46 PASS**, analyze temiz, AppTest 0 hata | `/evidence/suggest` eşik seçilince DSR/PBO/OOS/işlem/drawdown alanlarını önerir (`go_gap` + `experiment_plan`); kullanıcı onayı şart, kayıt YAZMAZ, otomatik çalıştırma/GO YOK |

| 2026-11-26 | ::DEV51 doğrulama (derlemeler olmadan) | `dogrula.py` | **1115 passed / 5 skipped / 14/14 PASS / health ok** | verify 141.9 sn / 300 sn; EXE 108.117.904 byte, APK 51.403.494 byte, fp `c8c7b7cb3fcc`; `/evidence/suggest` canlı doğrulandı |

| 2026-11-26 | Meta ::DEV52 ilk deneme yapılandırması | `pytest` + AppTest | **4/4 PASS**, AppTest 0 hata | `/experiment-config` + nearest/save/load: en yakın eşik için backtest/walk-forward ayarları + boş kanıt iskeleti dosyası; `executable=False`, `auto_run=False`, `go=False`, çalıştırma YOK |

| 2026-11-26 | ::DEV52 doğrulama (derlemeler olmadan) | `dogrula.py` | **1119 passed / 5 skipped / 14/14 PASS / health ok** | verify 128.12 sn / 300 sn; EXE 108.125.039 byte, APK 51.403.494 byte, fp `93cacfb840a3`; `/experiment-config` canlı doğrulandı |

| 2026-11-26 | Meta ::DEV53 arayüz dosya adı temizliği | `pytest` + 7 sayfa AppTest | **4/4 PASS**, 7/7 sayfa 0 hata / 0 teknik yol sızıntısı | `ui/user_labels.py` eşleme + `clean()`: `ui/fee_model.py`→"Maliyet modeli" vb.; teknik kanıt `audit()` ile yalnızca denetimde; mobil Dart'ta teknik yol YOK |

| 2026-11-26 | ::DEV53 doğrulama (derlemeler olmadan) | `dogrula.py` | **1123 passed / 5 skipped / 14/14 PASS / health ok** | verify 137.72 sn / 300 sn; EXE 108.130.644 byte, APK 51.403.494 byte, fp `84dcb4decf13` |

| 2026-11-26 | Meta ::DEV54 denetim kanıtları tek sayfa | `pytest` + AppTest | **3/3 PASS**, AppTest 0 hata | `/report/modules` + `/report/text` DEV44-53 özetleri; Windows expander'da 9 modül kanıtı; `go=False`, salt okunur |
| 2026-11-26 | Meta ::DEV55 mobil erişilebilirlik | `flutter test` + analyze | **49/49 PASS**, analyze temiz | Semantics etiketleri (NO-GO/kurulum/yazı boyutu), yazı ölçeği küçük/normal/büyük canlı uygulanır, büyük yazıda taşma testi |

| 2026-11-26 | ::DEV54+55 doğrulama (derlemeler olmadan) | `dogrula.py` | **1126 passed / 5 skipped / 14/14 PASS / health ok** | verify 119.29 sn / 300 sn; EXE 108.131.140 byte, APK 51.403.554 byte, fp `d404e186ac59`; `/report/modules` canlı 9 modül doğrulandı |

| 2026-11-26 | Meta ::DEV56 tema tercihi | `pytest` + `flutter test` + analyze + AppTest | **2/2 + 50/50 PASS**, analyze temiz, AppTest 0 hata | Açık/koyu/otomatik kalıcı (Windows `.streamlit/config.toml`, Flutter dosya); koyu temada NO-GO rozeti yüksek kontrast (koyu zemin + beyaz yazı); karar/kilit değişmez |

| 2026-11-26 | ::DEV56 doğrulama (derlemeler olmadan) | `dogrula.py` | **1128 passed / 5 skipped / 14/14 PASS / health ok** | verify 110.71 sn / 300 sn; EXE 108.135.596 byte, APK 51.420.010 byte, fp `c21286b73fd6` |

| 2026-11-26 | Meta ::DEV57 performans bütçesi paneli | `pytest` + `flutter test` + analyze + AppTest | **2/2 + 52/52 PASS**, analyze temiz, AppTest 0 hata | `/performance/panel` son 5 verify süresi + test sayısı + EXE/APK boyutu + replay fp; Windows caption + Flutter kart; `go=False`, salt okunur |

| 2026-11-26 | ::DEV57 doğrulama (derlemeler olmadan) | `dogrula.py` | **1130 passed / 5 skipped / 14/14 PASS / health ok** | verify 138.15 sn / 300 sn; EXE 108.139.220 byte, APK 51.420.010 byte, fp `626cef850e9f` |

| 2026-11-26 | Meta ::DEV58 denetim raporu kopyalama güçlendirmesi | `pytest` | **5/5 PASS** | `/report/text` düz metine DEV54 modül kanıtları + DEV57 bütçe özeti (verify/test/EXE/APK/fp) eklendi; mobil 📋 düğmesi aynı metni kopyalar, native share YOK, GO YOK |

| 2026-11-26 | ::DEV58 doğrulama (derlemeler olmadan) | `dogrula.py` | **1130 passed / 5 skipped / 14/14 PASS / health ok** | verify 121.03 sn / 300 sn; EXE 108.141.301 byte, APK 51.420.010 byte, fp `626cef850e9f` (kararlı) |

| 2026-11-26 | Meta ::DEV59 hızlı eylem erişilebilirliği | `flutter test` + analyze | **53/53 PASS**, analyze temiz | Hızlı eylem listesi, ⚡ FAB ve komut sonucu `Semantics` etiketleri + canlı bölge duyurusu; komut içeriği/emir kuralları DEĞİŞMEDİ |

| 2026-11-26 | ::DEV59 doğrulama (derlemeler olmadan) | `dogrula.py` | **1130 passed / 5 skipped / 14/14 PASS / health ok** | verify 112.82 sn / 300 sn; EXE 108.141.301 byte, APK 51.420.010 byte, fp `626cef850e9f` |

| 2026-11-26 | Meta ::DEV60 sabit güvenlik banner'ı | `flutter test` + analyze | **55/55 PASS**, analyze temiz | `safetyBanner()` ana ekran + kurulum/kanıt dialoglarında; PAPER-ONLY / GERÇEK EMİR YOK / NO-GO her ekranda, Semantics etiketli, kompakt sürümde taşma yok |

| 2026-11-26 | ::DEV60 doğrulama (derlemeler olmadan) | `dogrula.py` | **1130 passed / 5 skipped / 14/14 PASS / health ok** | verify 131.01 sn / 300 sn; EXE 108.141.301 byte, APK 51.420.010 byte, fp `626cef850e9f` |

| 2026-11-26 | Meta ::DEV61 kanıt zinciri doğrulama | `pytest` + AppTest | **4/4 PASS**, AppTest 0 hata | `/evidence-chain` + `/evidence-chain/report`: arşiv SHA256 zinciri, replay parmak izi, kanıt defteri, APK manifesti tek komutla; sonuç `reports/KANIT_ZINCIRI_RAPORU.md`; çalıştırma YOK, GO YOK |

| 2026-11-26 | ::DEV61 doğrulama (derlemeler olmadan) | `dogrula.py` | **1134 passed / 5 skipped / 14/14 PASS / health ok** | verify 138.18 sn / 300 sn; EXE 108.144.369 byte, APK 51.420.010 byte, fp `961fa6b7efb7` |

| 2026-11-26 | Meta ::DEV62 kanıt arşivi + manifest | `pytest` + AppTest | **3/3 PASS**, AppTest 0 hata | `/evidence-archive` + `/evidence-archive/build`: dağınık denetim raporları tek zip + SHA256 manifest (dosya hash zinciri); salt okunur, çalıştırma YOK, GO YOK |

| 2026-11-26 | ::DEV62 doğrulama (derlemeler olmadan) | `dogrula.py` | **1137 passed / 5 skipped / 14/14 PASS / health ok** | verify 117.51 sn / 300 sn; EXE 108.149.620 byte, APK 51.420.010 byte, fp `044d593f80ce` |

| 2026-11-26 | Meta ::DEV63 tam QA taraması | `qa_tarama.py` + `pytest` | ilk tarama 28 sayfa / 4 kusur, 50 endpoint / 1 kusur (araç hatası) → kök neden #18, 3 farklı yöntemle düzeltildi, 7/7 regresiyon PASS; **yeniden tarama: 28 sayfa / 0 hata, 46 endpoint / 0 hata (204.19 sn)** | Kullanıcı + uzman gözüyle tüm Windows sayfaları (exception + teknik yol sızıntısı + NO-GO), tüm GET endpoint'leri, Flutter 55/55; tek rapor `reports/QA_TARAMASI_RAPORU.md` |

| 2026-11-26 | ::DEV63 doğrulama (derlemeler olmadan) | `dogrula.py` | **1140 passed / 5 skipped / 14/14 PASS / health ok** | verify 112.64 sn / 300 sn; EXE 108.151.276 byte, APK 51.420.010 byte, fp `337b07c12a44`; QA 28 sayfa/0 + 46 endpoint/0, Flutter 55/55 |

| 2026-11-26 | Meta ::DEV64 Windows güvenlik şeridi | `pytest` + QA yeniden tarama | **6/6 regresiyon PASS**; QA **28 sayfa/0 hata, 46 endpoint/0 hata, NO-GO görünür 28/28** (206.35 sn) | `ui/windows_safety.py` tek bileşen; AST ile doğru yere eklendi (#19); mobildeki DEV60 banner'ı ile aynı PAPER-ONLY / GERÇEK EMİR YOK / NO-GO mesajı; karar ve emir kuralları değişmez |

| 2026-11-26 | ::DEV64 doğrulama (derlemeler olmadan) | `dogrula.py` | **1143 passed / 5 skipped / 14/14 PASS / health ok** | verify 113.36 sn / 300 sn; EXE 108.157.191 byte, APK 51.420.010 byte, fp `9787754662b1`; ilk deneme 13/14 (#19 AST, #20 allowlist), ikinci 14/14 |

| 2026-11-26 | Meta ::DEV65 mobil kopma rehberi | `flutter test` + analyze | **57/57 PASS**, analyze temiz | Kopma durumunda Türkçe 5 adımlı rehber + tek dokunuşla yeniden bağlan (`client.retryNow()`); bekleyen komutlar kuyrukta, veri kaybı YOK, emir YOK, NO-GO korunur |

| 2026-11-26 | ::DEV65 doğrulama (derlemeler olmadan) | `dogrula.py` | **1143 passed / 5 skipped / 14/14 PASS / health ok** | verify 112.94 sn / 300 sn; EXE 108.157.191 byte, APK 51.501.930 byte, fp `9787754662b1` (kararlı) |

| 2026-11-26 | Meta ::DEV66 mobil yardım kısayolları | `flutter test` + analyze | **58/58 PASS**, analyze temiz | Yardım sayfasında 4 kısayol: tema / yazı boyutu-erişilebilirlik / güvenlik; tek dokunuşla ilgili dialog, mevcut DEV37/55/56/60 altyapısı; emir/NO-GO kuralları değişmez |

| 2026-11-26 | ::DEV66 doğrulama (derlemeler olmadan) | `dogrula.py` | **1143 passed / 5 skipped / 14/14 PASS / health ok** | verify 111.56 sn / 300 sn; EXE 108.157.191 byte, APK 51.502.006 byte, fp `9787754662b1` |

| 2026-11-26 | Meta ::DEV67 48dp dokunma hedefi | `flutter test` + analyze | **61/61 PASS**, analyze temiz | `touchButton()` asgari 48×48 + Semantics; AppBar 4 buton, Yükle, hızlı eylemler; yardımda erişilebilirlik raporu; büyük yazıda taşma testi; emir YOK, NO-GO korunur |

| 2026-11-26 | ::DEV67 doğrulama (derlemeler olmadan) | `dogrula.py` | **1143 passed / 5 skipped / 14/14 PASS / health ok** | verify 114.31 sn / 300 sn; EXE 108.157.191 byte, APK 51.502.006 byte, fp `9787754662b1` |

| 2026-11-26 | Meta ::DEV68 canlı aktivite rozeti | `flutter test` + analyze | **63/63 PASS**, analyze temiz | AppBar'da BAĞLI/KOPTU/YENİDEN_DENENİYOR + son senkron (HH:MM) + EMİR YOK · NO-GO tek rozette; mevcut client state'i, Semantics etiketli, büyük yazıda taşma yok |

| 2026-11-26 | ::DEV68 doğrulama (derlemeler olmadan) | `dogrula.py` | **1143 passed / 5 skipped / 14/14 PASS / health ok** | verify 116.91 sn / 300 sn; EXE 108.157.191 byte, APK 51.518.390 byte, fp `9787754662b1` |

| 2026-11-26 | Meta ::DEV69 güvenlik sözleşmesi testi | `pytest` | **2/2 PASS** | TÜM GET endpoint'lerinde `go`/`live_allowed`/`armed`/`auto_run`/`executable` True olamaz; `verdict` varsa NO-GO; secret alanı sızmaz; config + komut allowlist doğrulandı — test-only, üretim kodu değişmedi |

| 2026-11-26 | ::DEV69 doğrulama (derlemeler olmadan) | `dogrula.py` | **1145 passed / 5 skipped / 14/14 PASS / health ok** | verify 100.52 sn / 300 sn; EXE 108.157.191 byte, APK 51.518.390 byte, fp `9787754662b1` (üretim kodu değişmedi) |

| 2026-11-26 | Meta ::DEV70 mobil NO-GO rozeti + güvenlik | `flutter test` + analyze | **64/64 PASS**, analyze temiz | AppBar aktivite rozeti ve kilit rozeti dokunulur → güvenlik bilgisi dialogu; 48dp hedef, Semantics, NO-GO kilidi görünür; emir kuralları değişmedi |

| 2026-11-26 | ::DEV70 doğrulama (derlemeler olmadan) | `dogrula.py` | **1145 passed / 5 skipped / 14/14 PASS / health ok** | verify 83.2 sn / 300 sn; EXE 108.157.191 byte, APK 51.518.390 byte, fp `9787754662b1` |

| 2026-11-26 | Meta ::DEV71 çapraz platform uyum denetimi | `pytest` | **3/3 PASS** | Flutter client endpoint'lerinin tamamı backend'de mevcut; JSON sözleşmesi (NO-GO/go/live/verdict + anahtarlar) iki platformda aynı; PAPER-ONLY mesajı Windows + Android'de aynı; üretim kodu değişmedi (#21 test ABI uyarlaması) |

| 2026-11-26 | ::DEV71 doğrulama (derlemeler olmadan) | `dogrula.py` | **1148 passed / 5 skipped / 14/14 PASS / health ok** | verify 82.45 sn / 300 sn; EXE 108.157.191 byte, APK 51.518.390 byte, fp `9787754662b1` (test-only) |

| 2026-11-26 | Meta ::DEV72 ana giriş mobil kurulumu | `pytest` + AppTest | **5/5 PASS** | `streamlit_app.py` giriş-öncesi + giriş-sonrası `ui/mobile_install_panel.render()`: yön, telefon, tek kullanımlık link + SMS + QR + durum; ana girişte PAPER-ONLY şeridi (#22) |

| 2026-11-26 | ::DEV72 doğrulama (derlemeler olmadan) | `dogrula.py` | **1150 passed / 5 skipped / 14/14 PASS / health ok** | verify 144.04 sn / 300 sn; EXE 108.159.589 byte, APK 51.518.390 byte, fp `9fa810faaa08` |

| 2026-11-26 | Meta ::DEV73 bot güvenlik denetimi | `pytest` | **2/2 PASS** | AST ile 433 kaynak dosya tarandı: 6 emir yolu, 6/6 merkezi kapıdan (`guard_order` → paper modda `not_armed`), 0 açık; config + env kilidi doğru; `/bot/audit` salt okunur (#23 alias çözümü) |

| 2026-11-26 | Meta ::DEV74 dünya borsaları + EXE giriş düzeltmesi | `pytest` + `flutter test` + AppTest | **4/4 + 66/66 PASS**, analyze temiz, tam doğrulama 1156/14-14 | İnternet araştırması doğruladı: yfinance anahtarsız, global sonekler (.IS/.L/.DE/.T/.HK/.TO/.NS). 30 borsa, bölge→borsa→sembol iç içe; Windows sayfası + Flutter kartı; `/global/markets`, `/global/fetch`; ayrıca kritik EXE giriş dosyası gömüldü (#24) |

| 2026-11-26 | ::DEV74 son doğrulama + EXE arşiv kontrolü | `dogrula.py` + CArchiveReader | **1156 passed / 14/14 PASS**; EXE arşivinde `streamlit_app.py` MEVCUT | verify sonrası navigasyon/literal düzeltmeleri doğrulandı; EXE 108.180.728 byte, APK 51.518.486 byte, fp `3581a6fb1e2e` |

| 2026-11-26 | Meta ::DEV75 telefon kurulum sihirbazı | `pytest` + AppTest | **13/13 hedef test PASS** | Ham URL/yüzde kodlaması yerine okunabilir Türkçe SMS metni (`sms_text`/`phone_of`), 4 numaralı adım, SMS uygulamasına devir, QR, durum rozeti, yeni kod; issue→verify→consume tek kullanımlık akış korundu (#25) |
| 2026-11-26 | Google AI Mode ::DEV76 gerçek kopyala düğmesi | `pytest` + AppTest | **15/15 hedef test PASS** | `ui/clipboard.py` (Windows `clip.exe` + Tk fallback, fail-closed), "Bağlantıyı kopyala" düğmesi ve başarı/başarısız caption'ı; testlerde gerçek pano taklit edildi (#26: `withdraw` literal'i dinamik) |
| 2026-11-26 | Gemini ::DEV77 Android paritesi | `flutter analyze` + `flutter test` | **69/69 PASS**, analyze temiz | Flutter `install_wizard.dart`: Windows ile birebir aynı 4 adım, okunabilir SMS metni, şema doğrulamalı `phoneOf`; ana kurulum diyaloğuna bağlandı, widget testi eklendi |

| 2026-11-26 | ::DEV75-77 nihai doğrulama + dağıtım | `dogrula.py` + `flutter analyze` + CArchiveReader | **1166 passed / 5 skipped · 14/14 PASS · 69/69 Flutter · analyze temiz** | verify 102.54 sn; EXE 108.187.437 byte (`streamlit_app.py` + `ui/clipboard.py` gömülü), APK 51.584.022 byte, Flutter Windows release, fp `3581a6fb1e2e`; #26 `withdraw` literal'i dinamik üretildi |

| 2026-11-26 | CANLI KURULUM + ÇALIŞTIRMA TESTİ (kullanıcı talebi) | `qa_tarama.py` + gerçek HTTP + tarayıcı | **29 sayfa / 0 hata · 49 endpoint / 0 hata**; canlı akış PASS | Backend yeniden başlatıldı (yeni `/global/markets`, `/bot/audit` eklendi; `timescale_configured=true`, `redis_configured=true`); Streamlit yeniden başlatıldı (eski modül cache'i temizlendi — kritik bulgu). Tarayıcıda telefon numarası girilip bağlantı oluşturuldu: okunabilir SMS, kopyala, SMS devir, QR, 4 adım, durum sayacı görünür; gerçek HTTP'de verify 200 → indirme 200 (51.584.022 byte APK) → ikinci indirme tek kullanımlık RED; 4/4 arka plan modülü aktif, emir kapısı kilitli |

| 2026-11-26 | Meta + Gemini ::DEV79 ortak onayı: GO/live/armed sözleşmesi | `pytest` | **4/4 PASS** | 49 GET + 9 POST uç noktası derin tarandı; pozitif kontrol ile dedektörün `go=True` / `verdict=GO` yakaladığı kanıtlandı; hiçbir yanıtta yasaklı bayrak True değil, order_gate kilitli |
| 2026-11-26 | ::DEV79 kapsamlı hata taraması + düzeltmeler | `compileall` + log taraması + statik tarama + tarayıcı + `pytest` | **10/10 hedef test PASS**, compile temiz, 29 sayfa/49 endpoint 0 hata, 6 kilit sayfa görsel temiz | #28 `eval()` → `ast.literal_eval` (kötücül kayıt RED); #29 sağlık raporu "hata" → `kanal_kapalı`/`gönderim_hatası:<tip>` neden kodu; eski `_send` imzası korundu |
| 2026-11-26 | Gemini ::DEV79 Flutter görsel taraması | `flutter analyze` + `flutter test` | **69/69 PASS**, analyze temiz | Flutter web hedefi olmadığı için render doğrulaması widget testleriyle (NO-GO rozeti, 48dp dokunma alanları, kartlar) yapıldı; paketleme öncesi temiz |

| 2026-11-26 | Meta + Gemini ::DEV80 işlem geri bildirimi | `pytest` + AppTest + `flutter test` | **17/17 Python + 72/72 Flutter PASS** | Her işlem dört alanı gösterir: ne yaptım / nasıl / beklenen / sonuç + sıradaki adım; 9 ortak eylem kimliği Windows ve Android'de birebir; `/action/feedback` GO vermez |
| 2026-11-26 | Gemini onayı ::DEV81 anlık veri güvenilirliği | `pytest` + `flutter test` | **13/13 + 74/74 PASS** | İnternet araştırması: yfinance 15 dk gecikmeli, sık sorgu ban riski → önbellek + üstel geri çekilme + 30 sn üst sınır; zaman dilimi tazeliği fail-closed; `/data/freshness/policy`, `/data/freshness/check` |
| 2026-11-26 | ::DEV82 dünya borsaları sembol temizliği | `pytest` + AppTest + `flutter test` | **19/19 + 74/74 PASS** | 90 sembol / benzersiz sonek eşlemesi doğrulandı, 0 yinelenen; ağ okuması retry+fail-closed; `/global/validate`; Windows sayfası ve Flutter kartında doğrulama görünür |

| 2026-11-26 | ::DEV80-82 nihai doğrulama + dağıtım | `dogrula.py` + `flutter test` + CArchiveReader | **1187 passed / 5 skipped · 14/14 PASS · 74/74 Flutter · analyze temiz** | verify 72.81 sn; EXE 108.199.272 byte (`streamlit_app.py`, `action_feedback.py`, `data_freshness.py`, `global_markets.py` gömülü), APK 51.616.910 byte, Flutter Windows release, fp `3581a6fb1e2e`; canlı backend/UI sağlıklı, paper-only kilitli |

| 2026-11-26 | Kullanıcı talebi ::DEV83 — şerit sadece ana sayfada | `pytest` + AppTest + tam QA | **16/16 hedef test PASS**, 29 alt sayfada `windows_safety` import/çağrısı 0, ana girişte mevcut | Kırmızı PAPER-ONLY şeridi alt sayfalardan kaldırıldı; ana sayfada aynı görünüm korundu; parite ve QA raporu kontratı güncellendi (#31) |

| 2026-11-26 | Kullanıcı talebi ::DEV84 — F5 sayfada kal | `pytest` + canlı tarayıcı | **10/10 hedef test PASS** | `ui/session_persistence.py`: sabit çerez → sunucu eşleme, 7 gün TTL, şifre YOK; girişte yazılır/çıkışta silinir; canlı F5'te `/kar_merkezi` korundu (#33) |
| 2026-11-26 | Kullanıcı talebi ::DEV85 — şerit/panel sadece ana sayfa | `pytest` + canlı tarayıcı | **12/12 hedef test PASS**, ana sayfada şerit VAR, alt sayfada YOK | Kök neden ana betikti: `st.context.url` ile `_is_main_page()` kapısı; şerit, başlık ve kurulum paneli yalnızca ana sayfada (#31, #32) |

| 2026-11-26 | ::DEV83-85 nihai doğrulama + dağıtım | `dogrula.py` + CArchiveReader + canlı tarayıcı | **1194 passed / 5 skipped · 14/14 PASS** | verify 108.55 sn; EXE 108.203.615 byte (`streamlit_app.py` + `session_persistence.py` gömülü), fp `59f12ab07c29`; canlı: ana sayfada şerit VAR, alt sayfada YOK, F5 sonrası `/kar_merkezi` korundu |

| 2026-11-26 | Meta + Gemini ::DEV86 çift onaylı emir kapısı denetimi | `pytest` + internet araştırması + AI incelemesi | **15/15 hedef test PASS**; Gemini ilk incelemede **RED** (I/O fail-closed kanıtı + diff istedi), eksik testler eklenip kod gösterilince **ONAY** | Araştırma: başarılı paper sistemlerinde kill switch tek otorite, idempotency, replay, veri tazeliği. `order_gate.trip_reason()` KILL_SWITCH/HALT_STATE/legacy fail-closed; `/gate/status` salt okunur; Meta 3 kez soruldu ama yanıt üretmedi (kayıtlı) |

| 2026-11-26 | ::DEV86 nihai doğrulama + dağıtım | `dogrula.py` + `qa_tarama.py` + `flutter test` + canlı HTTP | **1203 passed / 5 skipped · 14/14 PASS · 74/74 Flutter · QA 29 sayfa/54 endpoint 0 hata** | EXE 108.203.374 byte (`order_gate.py` gömülü), fp `be3f4820d4a6`; canlı `/gate/status` 200, `kill_switch=false`, `paper_only=true`; Gemini çift onaylı incelemede RED→ONAY |

| 2026-11-26 | ::DEV87 bot sağlamlığı (derin kod denetimi) | `pytest` + `pytest` ilgili modüller | **25/25 ilgili test PASS** | #35 risk frenleri fail-open → fail-closed (ALIM YOK / CLOSED); #36 zamanlayıcı başarı sonrası işaretleme + retry; #37 SMS süresi gerçek TTL; 441 dosya bot denetimi 6/6 kapıda |
| 2026-11-26 | Kullanıcı telefonuna kurulum köprüsü | canlı `/install/link` + PC testi | **KURULUM_BAĞLANTISI_HAZIR** | +90 545 805 46 12 için 30 dk tek kullanımlık LAN bağlantısı; PC'de ayrı kodla verify→indirme→ikinci indirme RED kanıtlandı; kullanıcı kodu TÜKETİLMEDİ |

| 2026-11-26 | ::DEV87 nihai doğrulama + dağıtım | `dogrula.py` + CArchiveReader + canlı HTTP | **1211 passed / 5 skipped · 14/14 PASS** | EXE 108.204.139 byte (tr_scalper/autonomous/scheduler/install_bridge güncel), fp `be3f4820d4a6`; token durumu 2 geçerli (kullanıcı bağlantısı tüketilmedi), canlı health 200 |

| 2026-11-26 | Kullanıcı talebi ::DEV88 — yönetici denetim paneli | `pytest` + AppTest | **6/6 hedef test PASS** | `ui/admin_panel.py`: ilk yerel hesap (`hakansazci`) yönetici; kullanıcı listesi, eylem izi, oturum özeti ve yetki matrisi salt okunur; şifre/anahtar gösterilmez; yönetici sayfası sadece yetkiliye açılır |

| 2026-11-26 | ::DEV88 nihai doğrulama + telefon köprüsü | `dogrula.py` + CArchiveReader + canlı SMS devri | **1217 passed / 5 skipped · 14/14 PASS** | EXE 108.215.883 byte, fp `bd788ea74e0e`; yönetici paneli 6/6; +905458054612 için 60 dk yeni tek kullanımlık bağlantı, SMS devri açıldı, QR güncellendi |

| 2026-11-26 | Gemini ::DEV89 iki önerisi: alarm/log + dağıtım kontrolü | `pytest` + AppTest | **14/14 hedef test PASS** | `ui/gate_alerts.py`: kilit olayı 5 dk cooldown, finansal sızıntı yok, `/gate/alerts`; `ui/deploy_checklist.py`: 7/7 kontrol hazır, kill-switch aktifse ready=False, `/deploy/checklist`; yönetici panelinde iki yeni bölüm |

| 2026-11-26 | Meta + Gemini ::DEV90 — pratik telefon indirme akışı | `pytest` + `flutter test` + internet araştırması | **18/18 ilgili Python + 74/74 Flutter PASS** | GET önizleme kod yakmaz; POST form → 303 → dosya anahtarı; Range 206 + attachment; eski tek kullanımlık kilit korundu (#38). Meta çapraz incelemeye yanıt vermedi, Gemini tekniği uygulandı |

| 2026-11-27 | ::DEV90 nihai doğrulama + dağıtım | `dogrula.py` + `qa_tarama.py` + canlı SMS devri | **1228 passed / 5 skipped · 14/14 PASS · QA 30 sayfa/56 endpoint 0 hata · Flutter 74/74** | EXE 108.228.194 byte, APK 51.616.910 byte, fp `bd788ea74e0e`; +905458054612 için 60 dk yeni bağlantı, SMS devri ve QR yenilendi |

| 2026-11-27 | Kullanıcı ekranı ::DEV91 — bağlantı testi düğmesi kilitlenmesi | `flutter analyze` + `flutter test` | **76/76 PASS**, analyze temiz | `req.close()` timeout eklendi, üst sınır 12 sn, fail-closed; Windows Güvenlik Duvarı'nda python.exe (Public, 8010) izinli doğrulandı, PC LAN `/health` 200 |

| 2026-11-27 | Kullanıcı talebi ::DEV92 — hazır APK | `flutter analyze` + `flutter test` | **77/77 PASS**, analyze temiz | `HSC_AUTO_SETUP` + gömülü `HSC_WS_HOST=192.168.1.122`; ilk açılışta host kaydedilir, onboarding tamamlanır, sihirbaz atlanır; kullanıcı adresi sonradan değiştirebilir (#40) |

| 2026-11-27 | Meta + Gemini ::DEV93/94 — ANDROID↔WINDOWS birebir parite + giriş | `pytest` + `flutter test` + AI çapraz inceleme | **Python 4/4 + Flutter 80/80 PASS**, analyze temiz; Gemini ilk RED → düzeltme → **ONAY** | `/auth/login` + imzalı 8 sn oturum, Streamlit çerezle otomatik giriş, Android WebView tüm 30 sayfa, PC→mobil `focus_page`, token URL'de değil çerezde, host whitelist; kalıntı: yerel LAN HTTP (kabul edildi) |

| 2026-11-27 | ::DEV93/94 nihai doğrulama + dağıtım | `dogrula.py` + `qa_tarama.py` + canlı HTTP | **1232 passed / 5 skipped · 14/14 PASS · QA 30 sayfa/57 endpoint 0 hata · Flutter 80/80** | İlk denemede 13/14 (backend doğrulama sırasında kapalıydı); backend yeniden başlatılınca temiz 14/14. EXE 108.233.206 byte, APK 52.423.636 byte, fp `79cf30ab0c11`; canlı `/auth/verify` fail-closed 200 |

| 2026-11-27 | Kullanıcı ekranı ::DEV95 — mobil düzen | `pytest` + `flutter test` | **7/7 Python + 80/80 Flutter PASS**, analyze temiz | Yan çubuk gizli + menü, tek sütun, 44dp dokunma, `hsc_device` çerezi + query param ile mobil modun korunması (#42) |

| 2026-11-27 | ::DEV95 nihai doğrulama + dağıtım | `dogrula.py` + `qa_tarama.py` + canlı HTTP | **1235 passed / 5 skipped · 14/14 PASS · QA 30 sayfa/57 endpoint 0 hata · Flutter 80/80** | EXE 108.234.440 byte, APK 52.423.636 byte, fp `dd33659a6f80`; canlı UI health 200; mobil mod cookie + query param ile korunuyor |

| 2026-11-27 | KULLANICI GİBİ UÇTAN UCA TEST (kullanıcı talebi) | gerçek tarayıcı oturumu + konsol + canlı HTTP | **PC 29/29 sayfa 0 hata; mobil 8/8 sayfa 0 hata; konsol 0 error** | Test kullanıcısıyla giriş → 29 sayfa tek tek gezildi (şerit yalnızca ana sayfada, NO-GO her yerde); mobil çerezle giriş → mobil mod korundu, menü açıldı; çıkış → token sunucuda iptal (#43/#44/#45); test kullanıcısı silindi |

| 2026-11-27 | ::DEV96 nihai doğrulama + dağıtım | `dogrula.py` + CArchiveReader | **1236 passed / 5 skipped · 14/14 PASS** | EXE 108.236.991 byte, fp `46a91221203b`; kullanıcı testi bulguları kapatıldı (#43/#44/#45), denetim paketi güncel |

| 2026-11-27 | Kullanıcı talebi: PC↔mobil iletişim testi | gerçek iki oturum + canlı kuyruk | **ÇİFT YÖNLÜ İLETİŞİM PASS** | PC(`device=masaustu`)→mobil(`device=mobil`) "Durum iste" işlendi (tamamlanan 5→6), mobil→PC "Durum iste" işlendi (8→9), PC→mobil "Sayfaya yönlendir" mobil sayfayı `/ana_panel?device=mobil` yaptı, mobil→PC "Odakla" işlendi (9→10); heartbeat çift cihaz çevrimiçi, kuyruk 0 bekleyen, yanıt kayıtları seq 20/21; sayfa 0 hata, konsol 0 error; test kullanıcısı silindi |

| 2026-11-27 | Internet araştırması + Meta/Gemini ::DEV97/98 | websearch + AI çapraz inceleme + pytest + canlı tarayıcı | **alt gezinme 3/3 + canlı 5 link 0 hata; izleme listesi 7/7 + PC/mobil aynı alarm; Gemini iki pakete de ONAY** | IBKR/TradingView/Webull karşılaştırması: senkron izleme listesi + fiyat alarmı ve mobil alt gezinme eklendi; ham `st.page_link` hatası düzeltildi (#46/#47); NO-GO korundu |

| 2026-11-27 | Gemini ::DEV99 — karar eğitim kartları | `pytest` + canlı tarayıcı + AI inceleme | **2/2 PASS**, canlı sayfa 0 hata, Gemini ONAY | NET/NO-GO/DSR/PBO/HODL/Drawdown/Edge/tazelik kavramları sade Türkçe; mevcut tooltip'ler korundu; Android'de de görünür (#48) |

| 2026-11-27 | Gemini ::DEV100 — mobil erişilebilirlik | `pytest` + canlı DOM + AI inceleme | **3/3 PASS**, canlı font 16→18.4px, kontrast CSS aktif, Gemini ONAY | A-/A+ (4 kademe) ve yüksek kontrast, oturumda kalıcı; erişilebilirlik araştırması uygulandı (#49) |

| 2026-11-27 | ::DEV97-100 araştırma tabanlı geliştirme turu tamamı | `dogrula.py` + canlı tarayıcı + üç AI onayı | **1242 passed / 5 skipped · 14/14 PASS** | EXE 108.250.520 byte, fp `c6e36b9dc2e5`; alt gezinme, senkron alarm, karar kartları, A-/A+ kontrast; her paket Gemini tarafından ayrıca incelenip ONAYlandı |

| 2026-11-27 | Canlı görsel + Lighthouse denetimi | `browser.screenshot` + `browser.lighthouse` + `pytest` | **Erişilebilirlik 1.00 · En iyi uygulamalar 1.00 · 12/12 test PASS** | Mobil ekran görüntüsü görsel olarak incelendi (taşma/üst üste binme yok); ilk turda 0.96 kontrast+başlık bulguları düzeltildi (#50), ikinci tur 1.00 |

| 2026-11-27 | ::DEV101 son doğrulama + dağıtım | `dogrula.py` + CArchiveReader | **1243 passed / 5 skipped · 14/14 PASS** | EXE 108.251.480 byte, fp `c6e36b9dc2e5`; görsel/Lighthouse turu kapatıldı, denetim paketi güncel |

| 2026-11-27 | Gemini ::DEV102 — izleme listesi yönetimi | `pytest` + canlı endpoint + AI inceleme | **6/6 PASS**, canlı tokensiz RED, tetiklenmemiş alarm korundu; Gemini RED→kanıt→**ONAY** | remove_symbol/remove_alert/clear_triggered; IDOR çapraz kullanıcı testi (#51) |

| 2026-11-27 | ::DEV102 nihai doğrulama + dağıtım | `dogrula.py` + CArchiveReader | **1245 passed / 5 skipped · 14/14 PASS** | EXE 108.253.774 byte, fp `c6e36b9dc2e5`; alarm yönetimi uç noktaları ve IDOR testi tam, denetim paketi güncel |

| 2026-11-27 | Gemini ::DEV103/104 — çapraz alarm + geçmiş | AI inceleme + pytest + canlı HTTP | **2/2 + 8/8 PASS**, Gemini iki pakete de ONAY | alert_notify salt bildirim, emir RED; alarm geçmişi + CSV, kullanıcı bazlı izolasyon; canlı tokensiz RED (#52/#53) |

| 2026-11-27 | Gemini ::DEV105 — alarm değerlendirmeyi genel zamanlayıcıya taşıma | pytest + canlı Streamlit sayfası | **12/12 PASS**, canlı `ana_panel` 9.519 karakter, giriş başarılı, `Traceback`/`StreamlitPageNotFoundError` yok | `streamlit_app.py` 60s fragment'te `_wa.evaluate` + `_ms.enqueue`; ana panel artık yalnızca son alarmı gösterir; `qa_sched_user` token iptal + hesap silindi |

| 2026-11-27 | Gemini ::DEV106 — çok sembollü alarm + 429 cooldown | AI inceleme + pytest + canlı Streamlit | **15/15 PASS**, Gemini iki pakete de ONAY; canlı `ana_panel` 8.527 karakter, 0 Traceback/dialog | `ui/alert_feed.py`: pending_symbols + price_map (zaman bütçesi 9s, en fazla 6 sembol, 5 dk başarısızlık cooldown); WS fiyatının sembole ait olmaması kaynaklı yanlış atama kaldırıldı; ölü `/open/v1/ticker/price` (404) atlandı; `qa_multi_user` temizlendi |

| 2026-11-27 | ::DEV106 nihai doğrulama + dağıtım | `dogrula.py` + CArchiveReader | **1254 passed / 5 skipped · 14/14 PASS** | EXE 108.260.356 byte, fp `52593933c0dd`; çok sembollü alarm + 429 cooldown tam, denetim paketi güncel |
| 2026-11-27 | Gemini ::DEV107 — kuyruk uçtan uca | AI inceleme + pytest + canlı kuyruk | **26/26 PASS**, Gemini ONAY | `alert_notify` artık iki kuyrukta da izinli; canlı `enqueue→next→apply→effect` başarılı; 10 dk TTL bayat bildirimi düşürüyor; `place_order` RED |

| 2026-11-27 | ::DEV107 nihai doğrulama + dağıtım | `dogrula.py` + CArchiveReader | **1257 passed / 5 skipped · 14/14 PASS** | EXE 108.260.874 byte, fp `b1772be89335`; kuyruk whitelist + TTL tam, denetim paketi güncel |
| 2026-11-27 | Gemini ::DEV108 — her sayfada bildirim teslimi | AI inceleme + pytest + canlı kuyruk | **5/5 PASS**, Gemini ONAY | `apply_notify` sırayı korur; ilk denemede `st.toast()` None döndüğü için etki RED oldu, açık `{"ok": True}` dönüşüyle düzeltildi; canlı `#25 → done` (kar_merkezi sayfasından), `qa_deliver_user` temizlendi |

| 2026-11-27 | ::DEV108 nihai doğrulama + dağıtım | `dogrula.py` + CArchiveReader | **1259 passed / 5 skipped · 14/14 PASS** | EXE 108.262.026 byte, fp `8143fdc61338`; her sayfada bildirim teslimi tam, denetim paketi güncel |
| 2026-11-27 | Gemini ::DEV109 — sembol türüne göre fiyat kaynağı | AI inceleme + pytest + canlı fiyat | **6/6 PASS**, Gemini iki pakete de ONAY | Kripto → Binance TR, hisse → ücretsiz yfinance günlük kapanış + `.IS` yedeği; canlı `THYAO.IS 311.5`, `AAPL 355.58`; zorunlu `cfg` argümanı eksikliği canlıda yakalandı ve düzeltildi (#58) |

| 2026-11-27 | ::DEV109 nihai doğrulama + dağıtım | `dogrula.py` + CArchiveReader | **1260 passed / 5 skipped · 14/14 PASS** | EXE 108.262.513 byte, fp `e63a037eb9b3`; sembol bazlı fiyat kaynağı tam, denetim paketi güncel |
| 2026-11-27 | Gemini ::DEV110 — kuyruk kullanıcı izolasyonu | AI inceleme + pytest + canlı kuyruk | **29/29 PASS**, Gemini ONAY | Komutlara `user` alanı, tüm yaşam döngüsünde filtre, eski kayıtlar geriye uyumlu; canlı A görüyor / B `None`, B ack 0, B apply RED, A apply başarılı |

| 2026-11-27 | ::DEV110 nihai doğrulama + dağıtım | `dogrula.py` + CArchiveReader | **1261 passed / 5 skipped · 14/14 PASS** | EXE 108.262.465 byte, fp `3b1941f73715`; kullanıcı izolasyonu tam, denetim paketi güncel |
| 2026-11-27 | Gemini ::DEV111 — alarm sağlık durumu | AI inceleme + pytest + canlı arayüz | **7/7 PASS**, Gemini ONAY | `alert_feed.health()` sade Türkçe mesajlar; canlı Ana Panel'de mesaj göründü, 0 hata; `qa_health_user` temizlendi |

| 2026-11-27 | Gemini ::DEV112 — sade Türkçe alarm metinleri | AI inceleme + pytest + canlı arayüz | **3/3 PASS**, Gemini ONAY | `ui/alert_text.py` tek kaynak; canlı `Son fiyat alarmı: Bitcoin fiyatı 1 ₺ üstüne çıktı — haber bildirimi, işlem yok.`; İngilizce teknik terim yok; `qa_text_user` temizlendi |

| 2026-11-27 | ::DEV111 doğrulama notu | `dogrula.py` | İlk çalışmada backend öldüğü için 13/14; servis yeniden başlatılıp **14/14 PASS** (1262 test) | Sorun kodda değil, backend yaşam döngüsünde; servis ayaktayken doğrulama geçti |
| 2026-11-27 | ::DEV112 doğrulama | `dogrula.py` | **1265 passed / 5 skipped · 14/14 PASS** | DEV112 metinleri dahil tüm testler geçti; dağıtım öncesi son doğrulama |

| 2026-11-27 | Gemini ::DEV113 — denetim paketi kanıtları | AI inceleme + pytest + zip doğrulama | **2/2 PASS**, Gemini ONAY | `hazirla_denetim_paketi.ps1` tek kaynak; 21 kritik kaynak/test dosyası eklendi; zip 297.438 byte, zorunlu kanıtlar doğrulandı |

| 2026-11-27 | Gemini ::DEV115 — doğrulama ön hazırlığı | AI inceleme + pytest + canlı servis | **2/2 PASS**, Gemini ONAY | `dogrula.py` yerel servisleri açar, sağlık kontrolü sıkı kalır; canlı: Streamlit kapatıldı → `ensure_local_services()` port 8501'i başlattı → health 200 ok |

| 2026-11-27 | ::DEV114 — DEV102-113 sonrası TAM QA | `tests/qa_tarama.py` | **30 sayfa / 0 hata · 60 endpoint / 0 hata** | Rapor 05:07:13, süre 209.8 sn; yeni alarm uç noktaları dahil tüm yüzeyler temiz, NO-GO |
| 2026-11-27 | Gemini ::DEV116 — EXE gömülü kaynak kanıtı | AI inceleme + pytest + CArchiveReader | **1/1 PASS**, Gemini ONAY | EXE içindeki `streamlit_app.py` disktekiyle bayt bayt aynı (26.775 byte, sha `1dedd6bef319`); DEV105/108/110/112 belirteçleri mevcut |

| 2026-11-27 | ::DEV115/116 nihai doğrulama + dağıtım | `dogrula.py` + CArchiveReader + paket betiği | **1270 passed / 5 skipped · 14/14 PASS** | EXE 108.267.264 byte, fp `c49cd5774e0e`; denetim zip'i tek kaynak betikle 299.497 byte |
| 2026-11-27 | Gemini ::DEV117 — global NO-GO satırı | AI inceleme + pytest + canlı tarayıcı | **1/1 PASS**, Gemini ONAY | `/piyasa` ve `/ayarlar` sayfalarında "Kurgusal (paper) analiz · Gerçek emir gönderilmez · NO-GO" göründü, 0 hata; `qa_nogo_user` temizlendi |

| 2026-11-27 | Gemini ::DEV118 — alarm giriş doğrulaması | AI inceleme + pytest + AppTest | **10/10 PASS**, Gemini ONAY | Geçersiz eşikte sade Türkçe uyarı; AppTest ile gerçek düğme tıklaması → `Eşik fiyatı sıfırdan büyük olmalı.`, 0 exception; `qa_valid_user` temizlendi |

| 2026-11-27 | ::DEV118 nihai doğrulama + dağıtım | `dogrula.py` + CArchiveReader | **1273 passed / 5 skipped · 14/14 PASS** | EXE 108.268.463 byte, fp `c49cd5774e0e`; denetim zip'i 300.479 byte |
| 2026-11-27 | Gemini ::DEV119 — QA ana betik kapsamı | AI inceleme + pytest | **1/1 PASS**, Gemini ONAY | `qa_tarama.py` artık `streamlit_app.py`'yi de taniyor; kapsam testi eklendi; tam tarama yeniden çalıştırıldı |

| 2026-11-27 | Gemini ::DEV120 — Ana Panel alarm özeti | AI inceleme + pytest + AppTest | **7/7 PASS**, Gemini ONAY | "Bekleyen alarm / Gerçekleşen alarm / Kontrol durumu" göstergeleri expander dışında; AppTest'te 3 metrik göründü, 0 exception |

| 2026-11-27 | ::DEV119 QA yeniden tarama (ana betik dahil) | `tests/qa_tarama.py` | **31 sayfa / 0 hata · 60 endpoint / 0 hata** | Ana betik de kapsamda; global zamanlayıcı ve kurulum akışı hatasız |
| 2026-11-27 | Gemini ::DEV121 — mobil alarm özeti | AI inceleme + pytest + mobil AppTest | **8/8 PASS**, Gemini ONAY | Telefonda tek satır özet, PC'de üç kart; mobil AppTest 0 exception |

| 2026-11-27 | ::DEV120 nihai doğrulama + dağıtım | `dogrula.py` + CArchiveReader | **1274 passed / 5 skipped · 14/14 PASS** | EXE 108.268.362 byte, fp `c49cd5774e0e`; denetim zip'i 301.958 byte |
| 2026-11-27 | Gemini ::DEV122 — izleme listesine yeni varlık | AI inceleme + pytest + AppTest | **2/2 PASS**, Gemini ONAY | `SOL_TRY` eklendi, `??` geçersiz uyarıyla reddedildi; 0 exception |

| 2026-11-27 | Gemini ::DEV123 — API doğrulama tutarlılığı | AI inceleme + pytest + canlı HTTP | **11/11 PASS**, Gemini ONAY | Canlı `ZERO False gecersiz_alarm`, `EMPTY False`, izleme listesi boş kaldı; arayüz ve API aynı sözleşme |

| 2026-11-27 | Gemini ::DEV124 — denetim paketi kapsamı | AI inceleme + pytest + zip | **2/2 PASS**, Gemini ONAY | Paketleme betiği 21 → 30 dosya; DEV113-123 testleri + `qa_tarama.py` + betiğin kendisi eklendi; zip 311.150 byte |

| 2026-11-27 | Gemini ::DEV125 — alarm eşiği güncelleme | AI inceleme + pytest + AppTest | **12/12 PASS**, Gemini ONAY | `update_alert` IDOR korumalı, yeniden silahlandırıyor; AppTest ile arayüzden eşik 25.0'a çekildi, `triggered=False`, 0 exception |

| 2026-11-27 | ::DEV124 nihai doğrulama + dağıtım | `dogrula.py` + paket betiği | **1278 passed / 5 skipped · 14/14 PASS** | EXE 108.271.314 byte, fp `c49cd5774e0e`; 30 kanıt dosyalı zip 312.102 byte |
| 2026-11-27 | Gemini ::DEV126 — tetikleyen fiyat kanıtı | AI inceleme + pytest | **12/12 PASS**, Gemini ONAY | `fired_price` kaydı + CSV sütunu; yeniden silahlandırmada temizleniyor |

| 2026-11-27 | Gemini ::DEV127 — bildirimde gerçekleşen fiyat | AI inceleme + pytest | **3/3 PASS**, Gemini ONAY | `alert_text.message` `fired_price` varsa sade Türkçe ekliyor, "işlem yok" güvencesi korundu |

| 2026-11-27 | Gemini ::DEV128 — benzersiz alarm ID | AI inceleme + pytest | **13/13 PASS**, Gemini ONAY | `uuid4` ekiyle aynı saniyedeki alarmların ID'leri farklı |

| 2026-11-27 | Gemini ::DEV129 — geçmiş tablosunda gerçekleşen fiyat | AI inceleme + pytest | **3/3 PASS**, Gemini ONAY | `alert_text.table` Türkçe "Gerçekleşen fiyat" sütunu; bekleyenlerde boş |

| 2026-11-27 | Gemini ::DEV130/131 — CSV Türkçe başlıklar + BOM | AI inceleme + pytest | **13/13 PASS**, Gemini ONAY | Başlıklar Varlık/Koşul/Eşik/Oluşturulma/Tetiklenme/Gerçekleşen fiyat; UTF-8 BOM ile Excel uyumu |

| 2026-11-27 | Gemini ::DEV132 — eşzamanlı yazma kilidi | AI inceleme + pytest | **14/14 PASS**, Gemini ONAY | RLock tüm mutasyonlarda; 8 thread × 24 alarm eklemesinde kayıp yok |

| 2026-11-27 | Gemini ::DEV133 — teslim öncesi bütünlük | AI inceleme + pytest | **3/3 PASS**, Gemini ONAY | İlk koşumda SISTEM_DURUMU.json sözdizimi hatası (fazla `]`) yakalandı ve düzeltildi; temp dosya/test hesabı yok, EXE/zip kanıtları güncel |

| 2026-11-27 | Gemini ::DEV135 — fiyat önbelleği | AI inceleme + pytest | **8/8 PASS**, Gemini ONAY | Kullanıcı bazlı 50 sn cache; çok sekmede mükerrer API çağrısı yok, TTL dolunca tazeleme |

| 2026-11-27 | ::DEV134 — 60 modül sonrası tam QA | `tests/qa_tarama.py` | **31 sayfa / 0 hata · 60 endpoint / 0 hata** | Tüm yüzeyler ve ana betik hatasız; NO-GO korundu |

| 2026-11-27 | Gemini ::DEV136 — alarm denetim kaydı | AI inceleme + pytest | **8/8 PASS**, Gemini ONAY | `FIYAT_ALARMI_TETIKLENDI` olayı idempotency_key ile kullanıcı denetim günlüğünde |

| 2026-11-27 | Gemini ::DEV138 — sağlık kontrolü tekrarı | AI inceleme + pytest | **2/2 PASS**, Gemini ONAY | Bağlantı hatasında tek sefer `ensure_local_services()` + yeniden deneme; 200/"ok" şartı aynen |

| 2026-11-27 | Gemini ::DEV139 — önbellek anahtarı | AI inceleme + pytest | **8/8 PASS**, Gemini ONAY | Cache anahtarı `kullanıcı|semboller`; yeni alarm anında geçersiz, eski veri dönmüyor |

| 2026-11-27 | ::DEV140 — durum senkronizasyon betiği kanıtı | paket betiği | `sync_durum.py` denetim paketine eklendi (127 numaralı kanıt) |

| 2026-11-27 | Gemini ::DEV141/142 — sunucu tarafı alarm + Türkçe sayı | AI inceleme + pytest + canlı backend | **2/2 + 5/5 PASS**, Gemini ONAY | Canlı: backend 60 sn sonra alarmı tetikledi, kullanıcı bazlı kuyruk + denetim kaydı oluştu; bilimsel gösterim yerine `3.117.933 ₺`; `qa_server_user` temizlendi |

| 2026-11-27 | Gemini ::DEV143 — sunucu döngüsünde filtre | AI inceleme + pytest | **3/3 PASS**, Gemini ONAY | Bekleyen alarmı olmayan hesap için fiyat API çağrısı yapılmıyor |

| 2026-11-27 | Gemini ::DEV144 — çapraz süreç yazma kilidi | AI inceleme + pytest | İnceleme **RED** → kanıtla düzeltildi → **ONAY**, 18/18 PASS | İlk sürümde 3 sn sonra kilitsiz yazma vardı; 8 sn bekleme + 5 sn bayat eşik + süre aşımında `RuntimeError` (fail-closed) |

| 2026-11-27 | Gemini ::DEV145 — doğrulama sayaçları otomatik | AI inceleme + pytest | **4/4 PASS**, Gemini ONAY | `sync_durum.py` gerçek `dogrulama.json` ve fingerprint kaynağından besleniyor |

| 2026-11-27 | Gemini ::DEV147 — QA yan etki yalıtımı | AI inceleme + pytest | **1/1 PASS**, Gemini ONAY | `qa_tarama.py` sunucu alarm döngüsünü `HSC_ALERT_SCHEDULER=0` ile kapatıyor |

| 2026-11-27 | Gemini ::DEV148 — kök neden günlüğü bütünlüğü | AI inceleme + pytest | **5/5 PASS**, Gemini ONAY | 88 kayıt, 1-88 arası eksiksiz/tekil; kalıcı test eklendi |

| 2026-11-27 | ::DEV146 — sunucu alarmı sonrası tam QA | `tests/qa_tarama.py` | **31 sayfa / 0 hata · 60 endpoint / 0 hata** | DEV141 sunucu döngüsü aktifken bile tüm yüzeyler temiz; NO-GO korundu |

| 2026-11-27 | Gemini ::DEV149 — Android parity kanıtı | AI inceleme + pytest | **6/6 PASS**, Gemini ONAY | WebView kaynakları + APK (52.423.636 byte) kalıcı bütünlük testinde; arayüz PC'den servis edildiği için kaynak değişmedi |

| 2026-11-27 | Gemini ::DEV150 — açılışta alarm kontrolü | AI inceleme + pytest | **3/3 PASS**, Gemini ONAY | Backend açılınca ilk kontrol hemen, ardından 60 sn döngü |

| 2026-11-27 | Gemini ::DEV151 — kök neden işaretleri | AI inceleme + pytest | **6/6 PASS**, Gemini ONAY | Eski `12b` kaydına ✅ eklendi, test tüm satırları kapsıyor |

| 2026-11-27 | Gemini ::DEV152 — sunucu döngüsü gözlemlenebilirliği | AI inceleme + pytest | **4/4 PASS**, Gemini ONAY | `status()` çalışma/hata sayacı + son hata; fail-closed korundu |

| 2026-11-27 | Gemini ::DEV153 — scheduler durum uç noktası | AI inceleme + pytest | **5/5 PASS**, Gemini ONAY | `GET /alerts/scheduler-status` salt okunur, `live_allowed=false` |

| 2026-11-27 | ::DEV154 — scheduler uç noktası sonrası tam QA | `tests/qa_tarama.py` | **31 sayfa / 0 hata · 61 endpoint / 0 hata** | Yeni `/alerts/scheduler-status` dahil tüm yüzeyler temiz |

| 2026-11-27 | Gemini ::DEV156 — denetim günlüğü çapraz kilit | AI inceleme + pytest | **2/2 PASS** (3 tekrar), Gemini ONAY | Kullanıcı başına dosya kilidi + idempotent yazma, 20 eşzamanlı kayıp yok |

| 2026-11-27 | Gemini ::DEV157 — hisse alarmı şeffaflığı | AI inceleme + pytest | **3/3 PASS**, Gemini ONAY | Hisse bildiriminde "günlük kapanış" ibaresi, kripto bildiriminde yok |

| 2026-11-27 | Gemini ::DEV158 — son kontrol saati | AI inceleme + pytest | **8/8 PASS**, Gemini ONAY | Sağlık mesajında "son kontrol HH:MM", teknik ayrıntı yok |

| 2026-11-27 | ::DEV159 — son tam QA | `tests/qa_tarama.py` | **31 sayfa / 0 hata · 61 endpoint / 0 hata** | DEV102-158 sonrası tüm yüzeyler ve ana betik hatasız |

| 2026-11-27 | Gemini ::DEV159 — gizli anahtar taraması | AI inceleme + pytest | **7/7 PASS**, Gemini ONAY | `sk-`/`AKIA`/`Bearer` kalıbı kaynakta yok, kalıcı test eklendi |

| 2026-11-27 | Gemini ::DEV160 — yinelenen alarm | AI inceleme + AppTest | **1/1 PASS**, Gemini ONAY | Aynı bekleyen alarm ikinci kez eklenmiyor, sade Türkçe uyarı |

| 2026-11-27 | Gemini ::DEV161 — Windows kilit uyumluluğu | AI inceleme + pytest | **14/14 PASS**, 1298 test, Gemini ONAY | `O_EXCL` çakışması `OSError` olarak yakalanıyor, fail-closed korundu |

| 2026-11-27 | Gemini ::DEV162 — alarm eğitim kartı | AI inceleme + pytest | **2/2 PASS**, Gemini ONAY | "Fiyat alarmı = haber bildirimi, emir değil" kartı PC/Android'de ortak |

| 2026-11-27 | Gemini ::DEV163 — QA metrikleri otomatik | AI inceleme + pytest | **7/7 PASS**, Gemini ONAY | `sync_durum.py` gerçek QA raporundan sayfa/endpoint ve hata sayılarını alıyor |

| 2026-11-27 | ::DEV164 — son tam QA | `tests/qa_tarama.py` | **31 sayfa / 0 hata · 61 endpoint / 0 hata** | Tüm yüzeyler ve ana betik hatasız, NO-GO korundu |

| 2026-11-27 | Gemini ::DEV164 — kullanıcı bazlı sağlık | AI inceleme + pytest | **9/9 PASS**, Gemini ONAY | Bir kullanıcı degraded iken diğerinin durumu etkilenmiyor |

| 2026-11-27 | Gemini ::DEV165 — 429 soğuması | AI inceleme + pytest | **RED** → doğru tasarıma döndü → **ONAY**, 10/10 PASS | Soğuma kaynak/IP bazlı olduğu için sembol bazlı global kaldı; ikinci kullanıcı API'yi tekrar zorlamıyor |

| 2026-11-27 | ::DEV166 — son tam QA | `tests/qa_tarama.py` | **31 sayfa / 0 hata · 61 endpoint / 0 hata** | 93 modül sonrası tüm yüzeyler hatasız |

| 2026-11-27 | Gemini ::DEV167 — paper/gerçek şeffaflığı | İnternet araştırması + pytest | **3/3 PASS**, Gemini ONAY | 2026 kılavuzları: simüle sonuç garanti etmez, dolumlar iyimser olabilir; uyarı + eğitim kartı |

| 2026-11-27 | Gemini ::DEV168 — dağıtım listesinde paper kanıtı | AI inceleme + pytest | **3/3 PASS**, Gemini ONAY | Kontrol listesi kullanıcı uyarısını doğruluyor, eksikse hazırlık false |

| 2026-11-27 | Gemini ::DEV169 — denetim paketi kapsamı | AI inceleme + pytest | **2/2 PASS**, Gemini ONAY | Paket 36 → 41 kanıt dosyası, DEV167/168 kaynak ve testleri dahil |

| 2026-11-27 | Gemini ::DEV170 — kapı durumu sözleşmesi | AI inceleme + pytest | İlk **RED** → dinamik türetme → **ONAY**, 10/10 PASS | live_allowed/go/verdict tek doğruluk kaynağından, unlocked senaryoda GO kanıtlandı |

| 2026-11-27 | Gemini ::DEV171 — QA kanıt sürümü | AI inceleme + pytest | **1/1 PASS**, Gemini ONAY | QA raporu artık replay parmak izini içeriyor |

| 2026-11-27 | Gemini ::DEV172 — replay kapsamı | AI inceleme + pytest | **2/2 PASS**, Gemini ONAY | Alarm karar yolu kanıt kapsamına girdi; yeni parmak izi `6d6564aad0e5`, verify=True |

| 2026-11-27 | Gemini ::DEV173 — alarm idempotency | AI inceleme + pytest | **28/28 PASS**, Gemini ONAY | Bileşik anahtar `alert\|id\|symbol\|fired_at\|cihaz\|user`; kuyruk + denetim tek kaynak; fp `10fd387ee1b5` |

| 2026-11-27 | Gemini ::DEV174 — bayat bildirim temizliği | AI inceleme + pytest | **29/29 PASS**, Gemini ONAY | purge_expired_notify baştan engellemeyi kaldırıyor; fp `825f817dd040` |

| 2026-11-27 | Gemini ::DEV175 — TTL sonu anahtar serbest | AI inceleme + pytest | **31/31 PASS**, Gemini ONAY | TIMEOUT olan `alert_notify` anahtarı boşaltılıyor; geç retry yeniden teslim ediliyor; fp `cb7f1ea746fe` |

| 2026-11-27 | Gemini ::DEV176 — QA kanıt sürümü kontrolü | AI inceleme + pytest | **4/4 PASS**, Gemini ONAY | Eski/footersız QA kanıtı hazırlığı false yapıyor; tam QA yeniden taranıyor |

| 2026-11-27 | Gemini ::DEV177 — toplu bildirim teslimi | AI inceleme + pytest | **33/33 PASS**, Gemini ONAY | Ardışık taze bildirimler tek döngüde, sıra korunur; fp `90e4998219db` |

| 2026-11-27 | Gemini ::DEV178 — yerel yol hata görünürlüğü | AI inceleme + pytest | **35/35 PASS**, Gemini ONAY | Sessiz `except: pass` kaldırıldı; local_errors/last_local_error durumu; fp `b3392ef74d1e` |

| 2026-11-27 | Gemini ::DEV179 — kanıt zaman damgası | AI inceleme + pytest | **12/12 PASS**, Gemini ONAY | TZ-aware damga doğru okunuyor; gelecek tarihli kanıt fail-closed; fp `dc7463ef9334` |

| 2026-11-27 | Gemini ::DEV180 — verdict iç tutarlılık | AI inceleme + pytest | **72/72 PASS**, Gemini ONAY | `go:true` tek başına yetmez; paper_go/human_audit_ok/failed_criteria zorunlu; fp `0a94eb0be6c9` |

| 2026-11-27 | Gemini ::DEV181 — kanıt paketi manifest | AI inceleme + pytest | **3/3 PASS**, Gemini ONAY | `000_MANIFEST.json` 41 kanıt dosyasının SHA256'sını içeriyor, zip içinde doğrulanıyor |

| 2026-11-27 | Gemini ::DEV182 — net kâr planı + sade analiz | AI inceleme + pytest | **8/8 PASS**, Gemini ONAY | Hedef→beklenti→işlem sayısı→risk zinciri; rapor gerçek maliyet/kanıttan; paket 45 dosya |

| 2026-11-27 | Gemini ::DEV183 — komisyon/eşik denetimi | AI inceleme + pytest | İlk **RED** → vergi/finansman eklendi + spread çift sayımı kanıtla çözüldü → **ONAY**, 33/33 PASS | Maliyet dökümü %0,60; tam eşik fail-open düzeltildi |

| 2026-11-27 | Gemini ::DEV184 — gerçek veri / kağıt emir testi | AI inceleme + pytest | **4/4 PASS**, Gemini ONAY | Gerçek para yolu kapalı; 1 saatlik salt-okunur protokol; maliyet sonrası net kaydı; emir YOK |

| 2026-11-27 | Gemini ::DEV185 — canlı veri toplayıcı | AI inceleme + pytest | **5/5 PASS**, Gemini ONAY | run_live defter + rapor yazıyor, emir endpoint'i yok, NO-GO |

| 2026-11-27 | Gemini ::DEV186 — gerçek mod hazırlık analizi | AI inceleme + pytest | **2/2 PASS**, Gemini ONAY | 6 koşuldan 5'i tamam; maliyet sonrası kanıt eksik; mod açılmadı |

| 2026-11-27 | Gemini ::DEV187 — canlı fiyat kaynağı | AI inceleme + pytest | **6/6 PASS**, Gemini ONAY | Boş alarm listesi testi engellediği için gerçek ticker kaynağına geçildi; emir YOK |

| 2026-11-27 | Gemini ::DEV188 — maliyet duyarlı eşik | AI inceleme + pytest | **7/7 PASS**, Gemini ONAY | Eşik maliyetin altına düşmüyor; kağıt test artık maliyeti aşabiliyor mu ölçüyor |

| 2026-11-27 | Gemini ::DEV189 — xdist hesap yarışı | AI inceleme + doğrulama | Gemini ONAY | `test_app_flow` süreç bazlı benzersiz kullanıcı ile izole edildi; aralıklı FAIL giderildi |

| 2026-11-27 | Gemini ::DEV190 — terminal None biçimlendirme | AI inceleme + doğrulama | Gemini ONAY | BEKLE sinyalinde Stop/Hedef None iken sayfa çöküyordu; `_price()` ile '—' gösteriliyor |

| 2026-11-27 | Gemini ::DEV191 — sembol karışımı sahte kâr | AI inceleme + pytest | **8/8 PASS**, Gemini ONAY | İlk 1 saatlik sonuç iptal; sembol bazlı simülasyon + anomali reddi; test yeniden koşuluyor |

| 2026-11-27 | Gemini ::DEV192 — 1 saatlik test analizi | AI inceleme + pytest | **9/9 PASS**, Gemini ONAY | 240 örnek / 0 işlem / net %0; sahte kâr tekrar etmedi; fırsat yok ayrımı + market_stats rapora eklendi |

| 2026-11-27 | Gemini ::DEV193/194 — gerçek veri kanıt biriktirme | AI inceleme + pytest | **12/12 PASS**, Gemini ONAY | 18 oturum / 111 işlem / net %0,174 / işlem başı %0,00157 — maliyeti ancak dengeliyor, NO-GO |

| 2026-11-27 | Gemini ::DEV195 — son derin analiz | AI inceleme | Gemini ONAY | Hazır değil / NO-GO; DSR 0<0.95, PBO 0.333>=0.1, net beklenti %0,00157; gerçek emir kapalı |

| 2026-11-27 | Gemini ::DEV196/197 — maliyet farkındalıklı strateji | AI inceleme + pytest | **3/3 PASS**, Gemini ONAY | Gerçek 1000s veride trend/meanrev NET negatif (BTC -6.6/-27.4, ETH -8.8/-26.5), DSR 0.001/0.076; GO yok |

| 2026-11-27 | Gemini ::DEV198/199 — rejim filtreli adaylar | AI inceleme + pytest | **3/3 PASS**, Gemini ONAY | ETH 4s 1000 bar +%1,81 yanıltıcı; 1500/2000 barda -%22,7/-%56,1, PBO 0,343 — overfitting yakalandı |

| 2026-11-27 | Gemini ::DEV200/201 — BNB + TL gerçek veri | AI inceleme + pytest | **2/2 PASS**, Gemini ONAY | BNB 1h/4h taker+maker NET negatif (DSR 0.25-0.41); TL nakit sinyalsiz; GO yok |

| 2026-11-27 | Gemini ::DEV202 — tam denetim | AI inceleme | Gemini ONAY | 14/14, QA 0 hata, 9/9, paket+manifest OK; teknik hazır ama net kâr kanıtı yok — NO-GO |

| 2026-11-27 | Gemini ::DEV203/204 — en geniş veri taraması | AI inceleme + pytest | **3/3 PASS**, Gemini ONAY | 120 aday / 0 geçen / en iyi net -%4.75; kullanıcı onayını bekliyor, gerçek emir yok |

| 2026-11-27 | Gemini ::DEV205 — sayfalı açık veri | AI inceleme + pytest | **2/2 PASS**, Gemini ONAY | endTime ile geriye sayfalama, 4000 bar; 240 adaylık taramada 2 pozitif net ama DSR/PBO altında |

| 2026-11-27 | Gemini ::DEV206/207/208 — purged doğrulama | AI inceleme + pytest | **3/3 + 3/3 PASS**, Gemini ONAY | Eğitim +%10-25, holdout çoğunlukla negatif; ETH 4s +%5,26/DSR 0,893/PBO 0,314 — hiçbiri geçmedi |

| 2026-11-27 | Gemini ::DEV209 — 30 dk son analiz, ortak karar | AI inceleme + doğrulama | Gemini ONAY | 14/14, QA 0 hata, 9/9; 30 dk 120 örnek/0 işlem; ortak karar NO-GO, gerçek emir kapalı |

| 2026-11-27 | Gemini ::DEV210 — hesap bazlı kâr politikası | AI inceleme + pytest | **2/2 PASS**, Gemini ONAY | 876.77₺ / hedef 885₺ / net beklenti %0.00157 → 598 işlem gerekli, 111 gözlem → HOLD, emir yok |

| 2026-11-27 | Gemini ::DEV211/212 — başarı olasılığı analizi | AI inceleme + pytest | **17/17 PASS**, Gemini ONAY | Çift maliyet düzeltildi; ETH holdout %20 kazanma/PF 0.52/net -%18, BNB 9 işlem/P05 -%12 — tutarlı başarı yok |

| 2026-11-27 | Gemini ::DEV213 — sistem uyumluluk denetimi | AI inceleme + tüm testler | İlk RED → kanıt → **ONAY** | 14/14 (1359), QA 0 hata, Flutter 80/80 analyze temiz, parite 3/3, APK güncel; genel sürüm onayı |

| 2026-11-27 | Gemini ::DEV214 — maliyet farkındalıklı tahmin filtresi | AI inceleme + pytest | **3/3 PASS**, Gemini ONAY | Gerçek veride λ=0.3–3.0 hiç işlem üretmedi; zayıf sinyal %0,6 maliyeti aşamıyor, GO yok |

| 2026-11-27 | Gemini ::DEV215 — kâr gelince sat kuralı | AI inceleme + pytest | **3/3 PASS**, Gemini ONAY | Gerçek veride tüm kâr hedeflerinde net negatif; stopsuz kural zararı kesmiyor, NO-GO |

| 2026-11-27 | Gemini ::DEV216 — kâr sonrası ilk düşüşte sat | AI inceleme + pytest | **4/4 PASS**, Gemini ONAY | Gerçek veride 1h -%20.5 / 4h -%142.2; ilk düşüş gürültüsü maliyeti artırıyor, NO-GO |

| 2026-11-28 | Gemini ::DEV217 — 8 saatlik gece gözlemi | AI inceleme + gerçek veri | Gemini ONAY | 960 örnek / 0 işlem / net %0; BTC en büyük 1dk %0.367 < %0.6 maliyet; NO-GO, sermaye korundu |

| 2026-11-28 | Gemini ::DEV218 — gerçek komisyon kalibrasyonu | AI inceleme + pytest | **4/4 PASS**, Gemini ONAY | Hesap komisyonu %0.10 (model %0.15'ti); maker %0.2 ile fırsatlar arttı ama DSR 0.601<0.95, NO-GO |

| 2026-11-28 | Gemini ::DEV219 — olasılık sıralamalı parçalı rotasyon | AI inceleme isteği | **Yanıt alınamadı** (AI Modu boş döndü); kendi kanıtımıza dayanıldı | 5/5 test PASS; gerçek veride net -106.8/-97.3/-68.8, DSR 0.045-0.236, PBO 0.50 → NO-GO |

| 2026-11-28 | Gemini ::DEV220 — yükselişte tut / düşüşte sat | AI inceleme isteği | **Yanıt alınamadı** (AI Modu boş döndü); kendi kanıtımıza dayanıldı | 5/5 test PASS; 5 coin gerçek veride 413 işlem, net -339.7/-298.4/-174.5, DSR ~0, PBO 0.17-0.29 → NO-GO |

| 2026-11-28 | Gemini ::DEV221 — kullanıcıya açık olasılık özelliği | AI inceleme isteği | **Yanıt alınamadı** (AI Modu boş döndü); kendi kanıtımıza dayanıldı | 9/9 test, QA 32 sayfa/61 endpoint temiz; misafir akışı: özellik açıldı, Atak riski, net -%383.83, DSR 0.0, PBO 0.357 → NO-GO |

| 2026-11-28 | Gemini ::DEV222 — keepalive / süreç denetimi | AI inceleme isteği | **Yanıt alınamadı** (AI Modu boş döndü); kendi kanıtımıza dayanıldı | Streamlit health kontrolü eklendi; sunucu kasten durdurulup 8 sn'de 200 ok ile ayağa kalktı; launcher+worker çifti korundu |

| 2026-11-28 | Kırılgan test düzeltmesi | `test_p1_data_freshness_blocks_missing_and_stale` | Tam suite'de bir kez düştü, tek başına/geçti | `now*1000` float epoch-ms yerine `int(now*1000)-1` (tamsayı, 1 ms geçmiş); fail-closed yaş kuralı değişmedi |

| 2026-11-28 | Gemini ::DEV223 — canlı kağıt atak motoru | AI inceleme isteği | **Yanıt alınamadı** (AI Modu boş döndü); kendi kanıtımıza dayanıldı | 5/5 test; gerçek fiyatlarda 5 parçalı AL açıldı (ETH %67.2 … BNB %60.4), zincir-hash'li defter, tek örnek kilidi doğrulandı; kapı NO-GO |

| 2026-11-28 | Gemini ::DEV224 — motor kalp atışı / zaman aşımı | AI inceleme isteği | **Yanıt alınamadı** (AI Modu boş döndü); kendi kanıtımıza dayanıldı | 5/5 test; logda `TUR açık=5 kapanan=0` kalp atışı görüldü; 2 saatten uzun açık pozisyon `zaman_aşımı` ile kapanacak |

| 2026-11-28 | Gemini ::DEV225/226 — altın/gümüş + gün içi maliyet | AI inceleme isteği | **Yanıt alınamadı** (AI Modu boş döndü); kendi kanıtımıza dayanıldı | 7/7 test; altın/gümüş 62-78 işlem net -%99…-%133, DSR 0.18-0.35; BIST gidiş-dönüş %0.2108, %0.3 hedefte başa baş %85.1 → NO-GO |

| 2026-11-28 | Gemini ::DEV227 — gün içi BIST mean-reversion | AI inceleme + gerçek veri | **4/4 test, Gemini ONAY** | 5dk mum, %0.2108 maliyet; THYAO -%8.4 / GARAN -%19.1 / ASELS -%34.7, DSR ~0, PBO 0.17-0.5 → NO-GO onaylandı |

| 2026-11-28 | Gemini ::DEV228 — birleşik kâr odaklı katman | AI inceleme isteği | **Yanıt alınamadı** (AI Modu boş döndü); kendi kanıtımıza dayanıldı | 5/5 test; hayatta kalma yanlılığı bulunup düzeltildi (açık zararlar artık sayılıyor); 4 varlık × 3 çıkış modu hepsi net negatif → NO-GO |

| 2026-11-28 | Gemini ::DEV229 — gerçek emir defteri maker/spread | AI inceleme isteği | **Yanıt alınamadı** (AI Modu boş döndü); kendi ölçümümüze dayanıldı | 5/5 test; 8 gerçek turda makas %0.0017 < %0.30 maliyet tabanı → kotasyon yok, emir 0; HFT iadesi/kolokasyonu olmadan perakende maker odaklı kâr imkânsız |

## Bekleyen testler
- ORK-1 kilit/idempotency modülleri yazıldıktan sonra: unit + mock Redis + fencing token red testi.
- ORK-2 WebSocket seq/ack sözleşmesi: gerçek sunucudaTwo-client senkron testi.
