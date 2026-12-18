# Otonom Test / Doğrulama ve Canlı Sağlık Turu — 2026-12-18

Kapsam: gerçek durumu ölçmek; strateji değil. Kurallar: yalnız gerçek veri, canlı emir yok, sır yok, push/AWS/Azure yok, `allow_real_orders: false`, KILL_SWITCH/HALT oluşturulmadı, servis yeniden başlatılmadı. İlgisiz kirli dosyalara dokunulmadı. Kod/test değişikliği **yapılmadı**; yalnız bu rapor ve `docs/otonom_kuyruk.md` güncellendi.

## 1. Tam pytest

Komut (06:18:24'te başlatıldı):

```
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests --ignore=tests/test_exe_embedding.py --ignore=tests/test_final_integrity.py -q
```

- Toplama: `2957 tests collected in 3.59s` (`--collect-only -q` ile doğrulandı).
- Koşum **tamamlanamadı**: 1604 test işlendi (`53%` satırı + 20 nokta), **9 F** görüldü; `tests/test_orchestrator_protocol.py::test_fanout_to_other_device` testinde sonsuz beklemede kaldı (son ilerleme 06:30:54; yaklaşık 28 dk sonra durduruldu). Bu nedenle tam özet satırı ve `ELAPSED/EXIT` satırı oluşmadı. Son log kuyruğu:

```
........................................................................ [ 48%]
...........................................................F............ [ 51%]
........................................................................ [ 53%]
....................
```

- Durdurulan koşunun gözlenen kısmı: **1604 test, 9 kırık, 0 atlanan**; kalan 1353 test hakkında bu turda sonuç yok.
- **Takılmanın kök nedeni:** `tests/test_orchestrator_protocol.py` bu turdan önce kirliydi (git'te `M`). Fixture `fresh_ws_state` tracker'ı sıfırlıyor (`:27-32`), fakat değiştirilmiş test `test_fanout_to_other_device` boş catch-up kuyruğundan 2 mesaj okumaya çalışıyor (`:84-87`: `for _ in range(2): a.receive_json()`). Kuyruk boş olduğu için `receive_json()` sonsuza kadar bekliyor. Kirli dosyaya dokunulmadı.
- Ayrıca başka bir oturumdan gelen `pwsh` süreçleri de aynı testte takılı kalmıştı (bizim süreçlerimiz değil; müdahale edilmedi).

### 1.1 Kırık testlerin kök nedenleri (hedefli tekrar)

Komut:

```
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_app_version.py tests/test_endpoint_safety_contract.py tests/test_mobile_session.py tests/test_exe_bundle_complete.py -q --tb=short
```

Sonuç: **`9 failed, 15 passed, 14 warnings in 38.93s`** (EXIT=1). Tam pytest'te görülen 9 kırıkla aynı liste. Hepsi bu turdan önce var olan kirli/izlenmeyen dosyalardan kaynaklanıyor; bu dosyalara dokunulmadı.

| Kırık test(ler) | Gerçek hata | Kök neden (kirli dosya) |
|---|---|---|
| `tests/test_app_version.py::test_uzak_erisim_token_ister_yerel_serbest` | `POST /auth/login` HTTP 500; `NameError: name 'mobile_auth_service' is not defined` | `backend/app/main.py:1055,1062`; dosya kirli, yeni fabrikalar `_mobile_auth_service()` adıyla eklenmiş ama bu satırlar eski adsız kullanımda (ayrıca `:240,311,2294,2302,2308` aynı risk) |
| `tests/test_app_version.py::test_guvenlik_basliklari` | `assert 'DENY' == 'SAMEORIGIN'` (`x-frame-options`) | `backend/app/core/security.py:452` DENY veriyor; izlenmeyen `backend/app/core/middleware.py` + kirli `backend/app/main.py:193` `setup_middleware(app)` ile çakışıyor; test `tests/test_app_version.py:47` SAMEORIGIN bekliyor |
| `tests/test_endpoint_safety_contract.py::test_all_get_endpoints_never_claim_go_or_live` | `GET /varliklar: HTTP 500`; `NameError: name 'portfolio_service' is not defined` | `backend/app/main.py:627`, fabrika `_portfolio_service()` iken eski ad kullanılmış; dosya kirli |
| `tests/test_mobile_session.py::test_endpoints` | `POST /auth/login` 500; aynı `NameError: mobile_auth_service` | `backend/app/main.py:1055`; kirli |
| `tests/test_exe_bundle_complete.py` (5 test) | Spec `collect_data_files/collect_all("streamlit")`, `collect_submodules`, `assets`, `hiddenimports` ve EXE içindeki `streamlit/static/index.html` yok | `HSC_Borsa_Analiz.spec` kirli: HEAD'deki 52 satırlık collect_all/collect_submodules/copy_metadata bloğu 12 satırlık minimal spec'e indirilmiş; `dist_windows/HSC_Borsa_Analiz.exe` de kirli |

**Düzeltme durumu:** Bu kırıkların tamamı, görev kuralı gereği dokunulmaması gereken önceden kirli/izlenmeyen dosyalardan geliyor. Bu turda kod/test düzeltmesi yapılmadı. Temiz HEAD ile doğrulama için önce bu kirli dosyaların sahibi tarafından düzeltilmesi veya ayrılması gerekir.

## 2. Flutter testi

Komut: `cd app && flutter test`

```
00:17 +124 ~1: All tests passed!
ELAPSED=24s EXIT=0
```

Sonuç: **124 passed, 1 skipped, 0 failed**, 24 saniye, EXIT=0. Flutter ortamı mevcut; testlerin tamamı koşuldu.

## 3. Git kontrolleri (gerçek çıktılar)

- `git diff --check` → EXIT=2:

```
reports/OTONOM_OZET.md:3: trailing whitespace.
+**Son güncelleme:** 2026-12-18 06:02:30  
```

Bu, bu turdan önce kirli olan ilgisiz `reports/OTONOM_OZET.md` dosyasından geliyor; tarafımızdan düzenlenmedi.

- `git log -1 --oneline`:

```
d9a8ad6 işlevsel tur: maker varsayılanı, fast_maker çağrısı, kâr koruma, denetim fail-closed, çevrimdışı grafik önbelleği
```

- `git status --short` (rapor yazılmadan önceki an; ilgisiz kirli dosyalar dokunulmadan duruyor):

```
 M .env.example
 M DENETIM_PAKETI/__pycache__/141_gercek_veri_paper_test.cpython-312-pytest-9.2.0.pyc
 M DENETIM_PAKETI/__pycache__/142_test_gercek_veri_paper_test.cpython-312-pytest-9.2.0.pyc
 M DENETIM_PAKETI/__pycache__/290_coklu_test.cpython-312-pytest-9.2.0.pyc
 M DENETIM_PAKETI/__pycache__/291_test_coklu_test.cpython-312-pytest-9.2.0.pyc
 M HSC_Borsa_Analiz.spec
 M backend/app/core/config.py
 M backend/app/main.py
 M backend/app/services/data_feeds.py
 M backend/app/services/signal_engine.py
 M borsa_bot/exchanges/binance_tr.py
 M daily_report.txt
 M dist_windows/HSC_Borsa_Analiz.exe
 M reports/DENETIM_KANIT_ARSIVI.zip
 M reports/KANIT_ZINCIRI_RAPORU.md
 M reports/OTONOM_OZET.md
 M tests/test_orchestrator_protocol.py
 M ui/engine.py
 M ui/oco.py
 M ui/tr_scalper.py
?? KAPSAMLI_TEST_RAPORU.md
?? backend/app/core/container.py
?? backend/app/core/middleware.py
?? backend/app/core/services.py
?? build_out.txt
?? docs/DENETIM_2026_12_17.md
?? pytest_full.txt
?? scripts/scan_secrets.py
```

Not: `reports/KANIT_ZINCIRI_RAPORU.md` tam pytest sırasında testlerin yan etkisiyle değişmiş olabilir; bize ait değildir, commit edilmedi.

## 4. Canlı sağlık (salt okuma; servis yeniden başlatılmadı)

Komutlar ve gerçek çıktılar:

```
curl -s -m 8 -o /tmp/health_8010.json -w '8010 HTTP=%{http_code}
' http://127.0.0.1:8010/health
8010 HTTP=200
curl -s -m 8 -o /tmp/ui_8501.html -w '8501 HTTP=%{http_code}
' http://127.0.0.1:8501/
8501 HTTP=200
```

`GET /health` gövdesi:

```json
{"ok":true,"status":"ok","paper_only":true,"live_allowed":false,"version":"48b869e","started_at":"2026-12-18T01:40:36.785603Z","timestamp":"2026-12-18T03:18:41.082886"}
```

- Yerel backend (`0.0.0.0:8010`): **HTTP 200**; panel (`0.0.0.0:8501`): **HTTP 200**.
- **Sürüm karşılaştırması:** canlı `/health version=48b869e`; `HEAD=d9a8ad6`. Canlı sürüm HEAD'in **3 commit gerisinde** (`576608e`, `2757454`, `d9a8ad6`). Canlı süreç `2026-12-18T01:40:36Z` (yerel 04:40:36) başlamış; `d9a8ad6` 06:16:25'te atıldı. Canlı süreç eski kodla çalışıyor; işlevsel turdaki `entry_order_type: limit`, `fast_maker_enabled` vb. değişiklikler canlıda yok. **Canlıya alınması için yeniden başlatma gerekir; bu turda başlatılmadı.**
- **`paper_only` = true**, **`live_allowed` = false** (`/health`). **`allow_real_orders` = false** (`config.yaml:195`); `/health` bu alanı ayrıca döndürmüyor. Gerçek emir kapalı.
- `users/aktif_parametreler.json`: **yok** (`ls: cannot access ... No such file or directory`).
- `users/KILL_SWITCH`: **yok** (`ls: cannot access ... No such file or directory`).
- **`users/koruma_surucusu.json`:** 578 bayt, içerik tamamen NUL (`nonzero=0`), JSON ayrıştırma hatası (`JSONDecodeError`); mtime `2026-12-18 00:46:18 +0300`. Önceki denetimde (`docs/DENETIM_2026_12_17.md:94`) `tur=907` yazıyordu. Bu dosyadan tur sayısı **okunamıyor**; turun ilerleyip ilerlemediği doğrulanamadı.
  - Yazıcı kod `backend/app/services/koruma_surucusu.py:158-165` `STATE.write_text(...)` ile atomik olmayan yazım yapıyor; `:168-176` bozuk JSON'da `{"ok": False, "reason_code": "durum_yok", "tur": 0}` döner.
  - Çalışan süreçlerde `koruma_surucusu` yok (yalnız uvicorn, Streamlit, `pythonw -m ui.autonomous` ve diğerleri). `users/KORUMA_SURUCUSU.lock` 17.12 19:45 tarihli ve içindeki PID 3472 artık `svchost` (bayat kilit). Koruma sürücüsünün canlıda çalışmadığı/bozuk durum dosyası bıraktığı görünüyor; bu turda başlatılmadı ve dosyaya yazılmadı.
- Diğer canlı kalp atışları güncel: `users/tr_autonomous_heartbeat.json` 06:21:39 (`robot_running: true`), `users/motor_heartbeat.json` 06:22:18, `users/live_feed_state.json` 06:22:20.

## 5. Açık riskler ve bekleyenler

1. **Önceden kirli dosyalar test paketini kırıyor:** `backend/app/main.py` (tanımsız `mobile_auth_service` / `portfolio_service` çağrıları), izlenmeyen `backend/app/core/middleware.py` (X-Frame-Options DENY çakışması), `HSC_Borsa_Analiz.spec` (collect_all/streamlit static kaldırılmış), `tests/test_orchestrator_protocol.py` (sonsuz catch-up beklemesi). Bunlar bu turun dışında ve kural gereği dokunulmadı; tam pytest bu düzeltilmeden yeşile dönmez.
2. **Tam pytest tamamlanamadı:** 2957 testten 1604'ü işlendi, 9 kırık; kalan 1353 test sonuçsuz. Kirli dosyalar temizlendikten sonra tam koşu tekrarlanmalı.
3. **Canlı süreç eski sürüm:** `/health version=48b869e`, HEAD `d9a8ad6`; canlıya alınması için yeniden başlatma gerekir (Hakan kararı; bu turda yapılmadı).
4. **Koruma sürücüsü durumu:** `koruma_surucusu.json` bozuk/NUL, yazıcı süreç yok görünüyor, kilit bayat; canlı koruma izlemesi için inceleme/onarım ve gerekiyorsa yeniden başlatma gerekir (Hakan kararı; bu turda müdahale yok).
5. **Değişmeyen karar maddeleri:** gerçek para/`allow_real_orders`, yield/parametre yayını, origin push, Azure, AWS senkron/restart, TLS/token canlıda, dinleme adresi 127.0.0.1, otomatik başlatma kaydı, KILL_SWITCH/HALT, kasa anahtarı taşıma, 2FA. Dokunulmadı.
6. **`git diff --check`:** ilgisiz `reports/OTONOM_OZET.md:3` trailing whitespace nedeniyle EXIT=2; bizim dosyalarımızda hata yok.
