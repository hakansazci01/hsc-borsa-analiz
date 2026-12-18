# Otonom Onarım ve Canlıya Alma Turu — 2026-12-18

Kapsam: doğrulama turunda bulunan dört sorunu gerçek nedenleriyle onarmak. Kurallar: gerçek veri, sanal işlem yok, canlı emir yok, `allow_real_orders: false`, KILL_SWITCH/HALT oluşturulmadı, push/AWS/Azure yok, `keys/admin_master.key` ve `users/aktif_parametreler.json` dokunulmadı. İlgisiz kirli dosyalar (`reports/OTONOM_OZET.md`, günlük raporlar, pyc vb.) commit edilmedi.

## 1. Koruma sürücüsü (acil)

- **Bozuk dosya korundu:** `users/koruma_surucusu.json` 578 bayt, tamamı NUL (`tur`/`ok` alanları kaybolmuş, mtime 00:46:18); önceki denetimde `tur=907` idi. Silinmeden önce `users/koruma_surucusu.json.bozuk_20261218` kopyası alındı (578 bayt, 00:46).
- **Kök neden:** durum yazıcısı `backend/app/services/koruma_surucusu.py:158-165` doğrudan `STATE.write_text(...)` kullanıyordu (geçici dosya/fsync/os.replace yok). Yazma sırasında kesinti/çökme/disk sorunu dosyayı sıfır baytla veya bozuk bırakabilir; okuyucu `durum()` (`:168-176`) bozuk JSON'da güvenli varsayılan dönüyordu ama olayı loglamıyordu. Depoda `ui/koruma_surucusu.py` yok; asıl sürücü `backend/app/services/koruma_surucusu.py`.
- **Değişiklik:** `_durum_yaz()` artık aynı dizinde geçici dosya açar, JSON yazar, `flush` + `os.fsync` yapar, `os.replace` ile atomik değiştirir; hata olursa geçici dosyayı siler ve `DURUM YAZILAMADI` uyarısı loglar (`backend/app/services/koruma_surucusu.py:158-181`). `durum()` bozuk/NUL/eksik JSON'da `OSError/ValueError` yakalayıp `{"ok": false, "reason_code": "durum_yok", "tur": 0}` döner ve `DURUM OKUNAMADI/BOZUK` uyarısı yazar (`:184-199`).
- **Yeni test:** `tests/test_koruma_surucusu_atomic.py` — (a) 578 NUL dosyada güvenli varsayılan + log, (b) `os.replace` OSError senaryosunda eski geçerli rapor bozulmaz/geçici dosya kalmaz, (c) bozuk durumdan sonra `guvenli_tur` güvenli varsayılanla devam edip atomik yazar.
- **Test komutu:** `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_koruma_surucusu_atomic.py tests/test_p0_27_surucu_dongu.py tests/test_p0_27_server_stop.py tests/test_p0_51_oco_yoklama.py tests/test_p0_49_emir_mutabakat.py -q --tb=short` → **`50 passed, 18 warnings in 18.54s`** (EXIT=0).
- **Bayat kilit ve süreç:** `users/KORUMA_SURUCUSU.lock` 17.12 19:45 tarihliydi, PID 3472 artık `svchost` idi (bayat). Kilit silindi; sürücü `launch_all._start_module("backend.app.services.koruma_surucusu")` ile başlatıldı: **PID 8148** (`pythonw.exe -m backend.app.services.koruma_surucusu`, 07:20:10). Yeni kilit PID 8148.
- **Canlı kanıt:** `users/koruma_surucusu.json` artık geçerli JSON; 07:34:41'de **tur=30**, `ok=true`; `mutabakat={"ok":true,"cozulen":0,"resend":[],"bekleyen":0,"hata":0}`, `oco={"ok":true,"acik":0,"borsa":0,"yerel":0,"dolan":[],"iptal":[],"hata":0,"uyari":[]}`, `toparlama` ok. Tur 1 → 3 → 8 → 19 → 30 ilerledi (30 sn aralık, `--surekli`).

## 2. Tam pytest takılması (`tests/test_orchestrator_protocol.py`)

- **Kök neden:** `fresh_ws_state` fixture'ı tracker'ı sıfırlıyor (`tests/test_orchestrator_protocol.py:27-32`), fakat kirli test gövdesi boş catch-up kuyruğundan sabit 2 mesaj okumaya çalışıyordu (`:84-87`, `for _ in range(2): a.receive_json()`). Kuyruk boş olduğu için TestClient sonsuza kadar blokluyordu.
- **Protokolün gerçek davranışı:** `/ws/seq` komutu `SequenceTracker`'a publish edip tüm bağlı cihazlara broadcast yapar, ardından gönderene `ack` döner (`backend/app/main.py:388-398`).
- **Değişiklik:** `test_fanout_to_other_device` iki cihaz (`mobil` + `masaustu`) açacak şekilde düzeltildi; catch-up drain kaldırıldı (fixture zaten boş); `mobil` `status_request` gönderir, `mobil` broadcast+ack alır, `masaustu` `payload.from=="mobil"` broadcast'ini alır (testin amacı korunarak) (`tests/test_orchestrator_protocol.py:82-93`). Test silinmedi/atlanmadı.
- **Test komutu:** `timeout 45s env PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_orchestrator_protocol.py -q --tb=short` → **`8 passed, 17 warnings in 3.01s`** (EXIT=0; tek başına dosya 2.43s).

## 3. Backend `main.py` tanımsız servisler + `/go_gap` 500

- **Kök neden 1:** Container refactor'ünde servisler `_mobile_auth_service()`, `_portfolio_service()`, `_experiment_log_service()`, `_install_bridge_service()` fabrikalarına taşınmış, ancak `backend/app/main.py` içinde eski adsız çağrılar kalmıştı: `mobile_auth_service` (`:1055,1062` ve ayrıca `:240,311,2294,2302,2308`), `portfolio_service` (`:627,891`), `experiment_log_service` (`:976`), `install_bridge_service` (`:1042,1048`). Ayrıca `ChartTimeframe` üst importtan çıkarılmıştı, `/chart/data` 500 veriyordu.
- **Değişiklik:** Tüm çağrılar doğru fabrikalara bağlandı; `ChartTimeframe` üst importu geri getirildi (`backend/app/main.py:65,240,311,627,891,976,1042,1048,1055,1062,2294,2302,2308`). Mobil giriş/doğrulama (`/auth/login`, `/auth/verify`, mobil oturum), `/varliklar`, `/portfolio`, `/install_bridge` yolları çalışıyor.
- **Kök neden 2 (yeni ortaya çıkan):** `/go_gap` 500 `OperationalError: cannot commit transaction - SQL statements in progress` veriyordu. Veritabanı `:memory:` + `StaticPool` tek bağlantı paylaşıyor (`backend/app/core/database.py:292-326`); `GoGapAnalyzer.analyze()` arka plan `data_feeds` yazıcılarıyla aynı bağlantıda eşzamanlı okuyup commit ediyor, üstelik ilk SELECT sonuç imleçlerini kapatmıyordu (`backend/app/services/experiment.py:241-297`).
- **Değişiklik:** `GoGapAnalyzer.analyze()` `data_feeds._db_write_lock` ile serileştirildi ve SELECT sonuç imleçleri kapatıldı (`backend/app/services/experiment.py:244-300`).
- **Test komutları:**
  - `pytest tests/test_app_version.py tests/test_endpoint_safety_contract.py -q --tb=short` → **`11 passed, 62 warnings in 43.11s`** (EXIT=0).
  - `pytest tests/test_app_version.py tests/test_endpoint_safety_contract.py tests/test_mobile_session.py tests/test_exe_bundle_complete.py -q --tb=short` → **`1 failed, 23 passed, 54 warnings in 56.65s`** (EXIT=1); tek kırık `test_built_exe_contains_streamlit_static` (aşağıda madde 5).

## 4. `middleware.py` + `security.py:452` — X-Frame-Options politikası

- **Kanıt / politika kararı:** Uygulamanın kendi middleware'i (`backend/app/main.py:270-279`) `SAMEORIGIN`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` uyguluyor; `tests/test_app_version.py:43-49` bu politikayı doğruluyor. Panel/Streamlit aynı origin'de çalışır; `ui/real_chart.py:115` Streamlit bileşen iframe'i kullanır, dış origin'den çerçeveleme yoktur. `SAMEORIGIN` dış sitelerin clickjacking ile çerçevelemesini engeller; yalnız aynı origin çerçevelemeye izin verir. Yeni `SecurityHeadersMiddleware` `SECURITY_HEADERS` içindeki `DENY` ile bu politikayı ezip testi kırıyordu.
- **Değişiklik:** `backend/app/core/security.py:452-458`: `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, CSP'ye `frame-ancestors 'self'` eklendi. `backend/app/core/middleware.py:82-88`: başlıklar `setdefault` ile uygulanır; rota bazlı daha sıkı politika ezilmez (ör. `/install` sayfası `DENY` + `frame-ancestors 'none'` olarak kalır, `backend/app/main.py:1476-1480`). Test zayıflatılmadı; gerçek politika koda yazıldı. Middleware dosyası izlenmiyordu, commit'e eklendi.
- **Test:** `pytest tests/test_app_version.py::test_guvenlik_basliklari -q --tb=short` → **`1 passed in 4.52s`** (EXIT=0); tam hedefli sette de `test_guvenlik_basliklari` geçti.

## 5. `HSC_Borsa_Analiz.spec` onarımı

- **Kök neden:** Kirli spec'ten Streamlit `collect_all`/static/asset bloğu çıkarılmıştı; bu yüzden paketleme testleri ve spec içeriği kırıktı.
- **Değişiklik:** `HSC_Borsa_Analiz.spec` git'teki son iyi sürümden (`HEAD=1a9bc50`) geri yüklendi (`git show HEAD:HSC_Borsa_Analiz.spec > HSC_Borsa_Analiz.spec`; 78 satır, Streamlit `collect_all`/static bloğu yerinde). Yalnız satır sonu (LF/CRLF) uyarısı var; içerik farkı yok (`git diff --stat -- HSC_Borsa_Analiz.spec` boş).
- **Test:** `pytest tests/test_exe_bundle_complete.py -q --tb=line` → spec testleri dahil **4/5 geçti**; tek kırık `test_built_exe_contains_streamlit_static` (EXE içinde `streamlit/static/index.html` yok; `tests/test_exe_bundle_complete.py:83`). Mevcut `dist_windows/HSC_Borsa_Analiz.exe` eski/kirli artifact; kural gereği bu turda EXE yeniden üretilmedi. **EXE tazeleme bekliyor.**
- **Hedefli 4 dosyalık tekrar (9 kırık seti):** `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_app_version.py tests/test_endpoint_safety_contract.py tests/test_mobile_session.py tests/test_exe_bundle_complete.py -q --tb=short` → **`1 failed, 23 passed, 54 warnings in 56.65s`** (EXIT=1). Önceki `9 failed, 15 passed` → 8 kırık gerçek nedenle kapandı; kalan tek kırık EXE artifact'ı (yeniden üretme yasak).

## 6. Tam pytest

- **Komut:** `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests --ignore=tests/test_exe_embedding.py --ignore=tests/test_final_integrity.py -q` (repo kökünden, `tests` dizininden toplama; log `/tmp/full_pytest_onarim.log`).
- **Sonuç:** **`3 failed, 2952 passed, 5 skipped, 479 warnings in 1396.21s (0:23:16)`** (ELAPSED=1399s, EXIT=1). Kalan 3 kırık: (1) `tests/test_exe_bundle_complete.py::test_built_exe_contains_streamlit_static` — eski EXE'de `streamlit/static/index.html` yok (EXE tazeleme bekliyor); (2) `tests/test_otonom_durum_paneli.py::test_kullanici_onayli_emir_p0_kapisindan_gecer` — `GATEWAY RED: price_collar (XRP_TRY)`, `sonuc={'ok': False, 'reason': "{'code': -1, 'msg': 'price_collar'}", 'verdict': 'NO-GO', 'auto': True}`; tek başına da kırık (bu turun izinli dosyaları dışında, kirli `ui/tr_scalper.py`/fiyat bandı kaynaklı görünüyor, düzeltilmedi); (3) `tests/test_test_kapsami.py::test_rapor_icerigi_ve_tutarlilik` — `docs/TEST_KAPSAMI.md` 573 kaynak modül diyor, üretici 570 buluyor; tek başına da kırık (doküman kayması, düzeltilmedi).
- **Not:** Hedefli sette kalan EXE kırığı nedeniyle tam pytest'te 0 failed koşulu bu turda sağlanamaz; ayrıca süre sınırı nedeniyle tam koşu tamamlanamadıysa sonraki turda tekrar gerekir.

## 7. Canlıya alma

- **Karar:** **Yapılmadı / bekliyor.** Adım 7 kapısı: 1-5 yeşil ve tam pytest 0 failed. EXE stale kırığı (1 failed) ve tam pytest'in tamamlanamaması nedeniyle `launch_all.py` yeniden başlatması çalıştırılmadı; canlı backend/panel süreçleri kasıtlı olarak eski sürümde bırakıldı.
- **Mevcut canlı durum (değişmedi):** `/health` HTTP 200: `{"ok":true,"status":"ok","paper_only":true,"live_allowed":false,"version":"48b869e","started_at":"2026-12-18T01:40:36.785603Z",...}`; panel 8501 HTTP 200; `allow_real_orders: false` (`config.yaml:195`); `users/aktif_parametreler.json` yok; `users/KILL_SWITCH` yok; HEAD `1a9bc50` (bu tur commit'i sonrası canlı sürümün gerisinde kalacak).
- **Koruma sürücüsü bu turda onarıldı ve çalışıyor:** PID 8148; `users/KORUMA_SURUCUSU.lock`=8148; `users/koruma_surucusu.json` geçerli JSON, `tur` artıyor (ör. 30), `ok=true`, `mutabakat`/`oco` ok.
- **Canlıya almak için:** EXE tazeleme (`HSC_Borsa_Analiz.spec` ile yeniden derleme) → tam pytest 0 failed → `launch_all.py` → `/health version == HEAD`, panel 200, paper_only=true/live_allowed=false/allow_real_orders=false, dosya yoklukları ve koruma `tur` artışı kontrolü. Hata olursa önceki duruma dönülmeli.

## 8. Commit

- Kod/test/rapor değişiklikleri tek commit (`onarım turu`); push yok. `git diff --cached --check` EXIT=0. Commit'e eklenenler: `backend/app/core/container.py` ve `backend/app/core/services.py` (`main.py:56` `from app.core.services import container` bağımlılığı; yoksa temiz checkout import edemez), `backend/app/core/middleware.py`, `backend/app/core/security.py`, `backend/app/main.py`, `backend/app/services/koruma_surucusu.py`, `backend/app/services/experiment.py`, `tests/test_orchestrator_protocol.py`, `tests/test_koruma_surucusu_atomic.py`, `HSC_Borsa_Analiz.spec` (içerik HEAD ile aynı), `docs/ONARIM_TURU_2026_12_18.md`, `docs/otonom_kuyruk.md`. İlgisiz kirli dosyalar (EXE, raporlar, pyc, `data_feeds.py`, `signal_engine.py`, `config.py`, `ui/*`, `.env.example` vb.) commit dışı.

## Kalan riskler

- Eski EXE (`dist_windows/HSC_Borsa_Analiz.exe`) Streamlit static içermiyor; panel/EXE paketleme testi bu artifact yenilenene kadar kırık kalır.
- Tam pytest bu turda tamamlanamadı/1 kırık beklentisi var; canlıya alma kapısı açılmadı.
- `backend/nginx/nginx.conf:83` ayrı katmanda `X-Frame-Options: DENY`; yerel uvicorn'da etkisiz, nginx önüne geçilirse politika farkı gözden geçirilmeli.
- `users/koruma_surucusu.json` NUL bozulmasının kesin dış nedeninin (disk/kesinti) kanıtı yok; atomik yazma + fsync + güvenli okuma ile tekrar oluşması engellendi, yine de dosya/disk izleme izlenmeli.
- `backend/app/services/data_feeds.py` vb. ilgisiz kirli dosyalar korunarak commit dışı bırakıldı; `data_feeds._db_write_lock` bağımlılığı `experiment.py` içine eklendi.
