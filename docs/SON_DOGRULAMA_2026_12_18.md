# Kapanış doğrulama belgesi — 2026-12-18 (hazırlık: 2026-12-21 04:31–04:38 +0300)

Bu belgedeki her satır gerçek komut çıktısına, dosya satırına veya önceki turda kaydedilmiş gerçek test çıktısına dayanır. Bu turda tam pytest ve flutter test yeniden koşulmadı; kod değiştirilmedi. Doğrulama hedefi: **HEAD `95fb930`** (`iş 4: uçtan uca test ve panel açıkları`).

## 1) Amaç ve kapsam

**Doğrulanan:**
- Git sürümü, dal, çalışma dizini, ortam sürümleri ve canlı süreç PID'leri.
- Son tam pytest, flutter test ve `flutter build apk --debug` sonuçları (önceki turun gerçek çıktısı).
- İş 3'ün 10 olgunluk maddesi: durum, test dosyası, commit.
- İş 4'te düzeltilen 4 panel açığı, eklenen testler ve kanıt.
- Güvenlik bayrakları (`allow_real_orders: false`), yasak dosyaların yokluğu, sır taraması.
- Yerel canlı kanıt: `/health`, panel sayfaları, koruma turu artışı.

**Doğrulanmayan:**
- AWS 13.60.38.51 sunucusu (SSH zaman aşımı; salt okunur kontrol yapılamadı).
- Azure (kapsam dışı; dokunulmadı).
- EXE imzalama (yapılmadı).
- Gerçek para modu (kapalı; canlı emir denenmedi).

## 2) Sürüm ve ortam

| Alan | Gerçek çıktı |
|---|---|
| Git HEAD | `95fb930f5ab6a3db2bb0798e484ba7156857d919` (`95fb930`) |
| Dal | `p0-edge-gate` |
| Python | `Python 3.12.10` (`.venv/Scripts/python.exe --version`) |
| Flutter | `Flutter 3.47.9 • channel stable`; `Dart 3.13.7` |
| İşletim sistemi | `Microsoft Windows NT 10.0.26300.0`; PowerShell `5.1.26100.10248` |
| Çalışma dizini | `C:/Users/hakan/OneDrive/Desktop/al sat boto` |
| Backend PID (`:8010`) | `12184` (`pythonw`) |
| Panel PID (`:8501`) | `11720` (`pythonw`) |
| Koruma sürücüsü PID | `29900` (`pythonw`) |

PID doğrulaması (`netstat -ano | grep LISTENING | grep -E ':8010|:8501'`):
```
TCP 0.0.0.0:8010 0.0.0.0:0 LISTENING 12184
TCP 0.0.0.0:8501 0.0.0.0:0 LISTENING 11720
```
`Get-Process -Id 29900,12184,11720` → üçü de `pythonw`.

## 3) Test kanıtı (son koşunun gerçek çıktısı)

### Tam pytest
Komut:
```
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests --ignore=tests/test_exe_embedding.py --ignore=tests/test_final_integrity.py -q
```
Sonuç (`/tmp/full_pytest_is4.log`, bitiş `2026-12-21 04:18:10 +0300`):
```
3046 passed, 5 skipped, 674 warnings in 1507.57s (0:25:07)
FULL_EXIT=0
```
0 failed.

### Flutter test
Sonuç (önceki tur, 2026-12-21; bu koşu için ayrı log dosyası tutulmadı):
```
124 passed, 1 skipped
FLUTTER_EXIT=0
```

### Flutter APK (debug)
Komut: `flutter build apk --debug` (`app/`), log `/tmp/flutter_build_is4.log`, tarih `2026-12-21 03:55:35 +0300`:
```
Running Gradle task 'assembleDebug'... 123,4s
√ Built build\app\outputs\flutter-apk\app-debug.apk
BUILD_EXIT=0
```
APK: `app/build/app/outputs/flutter-apk/app-debug.apk` (209.077.816 bayt, 2026-12-21 03:55:31 +0300).

## 4) İş 3 tablosu — 10 maddenin durumu

| # | Madde | Durum | Test dosyası | Commit |
|---|---|---|---|---|
| 1 | Emir güvenliği / idempotent emir kimliği | bitti | `tests/test_emir_kimligi_idempotent.py` (5 test) | `d0089ff` |
| 2 | Borsa/defter mutabakatı (iki ardışık fark → giriş kilidi + uyarı) | bitti | `tests/test_is3_mutabakat.py` | `359e967` |
| 3 | Veri tazeliği (yaş hesabı, bayat veri engeli, panel rozeti) | bitti | `tests/test_is3_veri_tazeligi.py` | `290216b` |
| 4 | Risk limitleri (günlük zarar, drawdown, toplam açık pozisyon, sembol sınırı) | bitti | `tests/test_is3_risk_limitleri.py` | `359e967` |
| 5 | Heartbeat alarmı (bayat/yok/bozuk tur → kritik bildirim) | bitti | `tests/test_takilma_uyarisi.py` | `290216b` |
| 6 | Acil durdurma yolu (fail-closed guard, kill/HALT, idempotent onay) | bitti | `tests/test_is3_acil_durdurma.py` | `290216b` |
| 7 | Bildirim ve günlük özet (tek nokta, kuru çalışma, günde bir kez) | bitti | `tests/test_is3_bildirim_ozet.py` | `359e967` |
| 8 | Backtest–canlı/paper paritesi (ortak sinyal/dolum/komisyon hattı) | bitti | `tests/test_is3_backtest_parite.py` (6 test) | `84d7267` |
| 9 | Yedek/geri yükleme provası (kapsam, sır dışlama, SHA eşitliği) | bitti | `tests/test_is3_yedek.py` | `0436319` |
| 10 | Gözlemlenebilirlik (ANA PANEL tek snapshot; veri yoksa `bilinmiyor`) | bitti | `tests/test_is3_gozlemlenebilirlik.py` | `0436319` |

10/10 madde bitti. İş 3 commit'leri: `290216b`, `359e967`, `0436319`, `84d7267` (madde 1 önceden `d0089ff`).

## 5) İş 4 bulguları (commit `95fb930`)

| # | Düzeltilen açık | Düzeltme | Test / kanıt |
|---|---|---|---|
| 1 | Giriş satırı rol göstermiyordu ve 4 dile kapalıydı; misafir bayrağı giriş/çıkışta temizlenmiyordu. | `ui/session_persistence.py::oturum_bilgisi()` kullanıcı adı + rol (`Yönetici/Kullanıcı/Misafir`), 4 dil; login/çıkış/restore `guest_read_only` temizliği. | `tests/test_is4_panel.py` (6 test); canlı tarayıcıda `misafir · Rol: Misafir` görüldü. |
| 2 | `Dosya:` etiketi ham Türkçeydi. | `ui/mobile_install_panel.py` içinde `i18n.m("Dosya: {p0} · {p1} MB · SHA256 {p2}…")`; `tr/en/de/ar` anahtarları. | `tests/test_is4_panel.py`; canlıda `Dosya: app-release.apk …` görüldü. |
| 3 | Rehber modalı uzun metinleri çevrilmiyordu; Türkçede `watchdog/scheduler` kalıyordu. | `ui/guide_ui.py` `tour/tip` `i18n.m`; 8 adım + 9 ipucu + modal etiketleri 4 dilde; `bekçi/zamanlayıcı`. | `tests/test_is4_panel.py`; canlıda `Adım 1 / 8 · Kayıt ol / Giriş yap`, `← Geri`, `Anladım, kapat` görüldü. |
| 4 | Ana ekran mobil kurulum paneli her açılışta geliyordu, kapatma yoktu. | `ui/mobile_install_panel.py` kişi başına `users/mobile_install_state.json` (`seen`/`dismissed`); `main_visible`/`dismiss_main`; `render("main_entry")` kapısı; “Kurulum panelini kapat” butonu. | `tests/test_is4_panel.py`; canlıda kapatma `dismissed: true` yazdı, yenilemede panel gelmedi. |

Ek testler: `tests/test_is4_panel.py` (6 test), `tests/test_is4_api.py` (3 test, gerçek FastAPI + izole paper_engine). Hedefli paketler: panel/i18n/oturum/mobil kurulum **97 passed**; API + mobil onay **19 passed**. Ayrıntı: `docs/UCTAN_UCA_TEST_2026_12_21.md`.

## 6) Güvenlik durumu

### Gerçek emir bayrağı
`config.yaml:201`:
```
  allow_real_orders: false
```
İlgili kuru çalışma / kapalı bayrakları:
- `config.yaml:144` `live: false`
- `config.yaml:146` `dry_run: true` (bildirim kuru çalışma; gerçek gönderim yok)
- `config.yaml:145` `armed: false`
- `config.yaml:83` `entry_order_type: limit`
- `config.yaml:178` `fast_maker_enabled: false`
- `scripts/sunucu_deploy.py:348,358-359` AWS deploy betiği varsayılan kuru çalışma; gerçek çalışma yalnız `--gercek`.

### Yasak dosyaların yokluğu
```
users/KILL_SWITCH yok
users/HALT yok
users/HALT_STATE yok
users/STOP yok
users/TR_SCALPER_STOP yok
users/aktif_parametreler.json yok
```
`keys/admin_master.key`: yerel diskte var (294 bayt, 2026-12-12 21:29); `git ls-files --error-unmatch keys/admin_master.key` → `error: pathspec 'keys/admin_master.key' did not match any file(s) known to git`. Dosya git dışı; içeriği okunmadı, dokunulmadı.

### Sırların repoda olmadığı kontrolü
İzlenen sır dosyası kontrolü:
```
git ls-files | grep -E 'admin_master|totp_master|(^|/)\.env$|secrets\.toml$|\.pem$|\.key$'
```
Çıktı: boş (izlenen gerçek sır dosyası yok; `.env.example`, `.streamlit/secrets.toml.example`, `backend/.env.example` örnek dosyaları hariç).

Desen taraması:
```
git grep -nIE 'BEGIN [A-Z ]*PRIVATE KEY|AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9]{20,}|[0-9]{8,10}:[A-Za-z0-9_-]{35}' HEAD -- . ':!*.example'
```
Çıktı (değer maskeli): tek eşleşme `HEAD:tests/test_sir_tara.py:39` — test içi sahte `-----BEGIN PRIVATE KEY-----` örneği. Gerçek anahtar/token eşleşmesi yok.

Git dışı tutma kuralları (`git check-ignore -v`):
```
.gitignore:33:.env                      .env
.gitignore:32:.streamlit/secrets.toml   .streamlit/secrets.toml
.gitignore:101:keys/                    keys/admin_master.key
.gitignore:35:users/                    users/totp_master.key
```
Not: `scripts/sir_tara.py` sezgisel tarayıcısı örnek/doküman/test dosyaları dahil 387 aday satır listeliyor; bu adaylar gerçek sır olarak doğrulanmadı ve bu belgeye değer yazılmadı.

## 7) Canlı kanıt (doğrulama anı: 2026-12-21 04:36–04:38 +0300, süreçler HEAD `95fb930`)

`curl -s -w "\nHEALTH=%{http_code}\n" http://127.0.0.1:8010/health`:
```json
{"ok":true,"status":"ok","paper_only":true,"live_allowed":false,"version":"95fb930","started_at":"2026-12-21T01:22:33.853664Z","timestamp":"2026-12-21T01:36:35.112245+00:00"}
```
`HEALTH=200`; `version=95fb930` = HEAD. `paper_only=true`, `live_allowed=false`.

Panel sayfaları:
```
path=/ code=200
path=/ana_panel code=200
path=/karar_ekrani code=200
path=/kar_merkezi code=200
path=/ayarlar code=200
```
Koruma turu (`users/koruma_surucusu.json` alanı `tur`, 3 sn arayla bekleme):
```
tur 8001 -> 8002 (bekleme 21.0 sn) artis=True
```
Yasak dosyalar yukarıdaki gibi yok; `allow_real_orders: false`.

## 8) Doğrulanamayanlar

- **AWS 13.60.38.51:** `ubuntu@13.60.38.51:22` SSH bağlantısı `Connection timed out` (exit 255). Salt okunur `/health`/servis/log kontrolü yapılamadı; kod senkronu ve servis restart yapılmadı.
- **Azure:** kapsam dışı; dokunulmadı.
- **EXE imzalama:** yapılmadı; imza kontrolü yapılmadı.
- **Gerçek para modu:** kapalı (`allow_real_orders: false`, `paper_only=true`, `live_allowed=false`); gerçek emir denenmedi.
- **Bu turda yeniden koşulmayanlar:** tam pytest ve flutter test (madde 3'teki önceki tur çıktıları kullanıldı).

## 9) Hakan'ın kararını bekleyen maddeler

- AWS sunucusuna senkron/restart yapılsın mı (SSH erişimi yok; ayrı onay gerekir)?
- `p0-edge-gate` dalı origin'e push edilsin mi?
- Gerçek para modu / `allow_real_orders` açılsın mı?
- Ayrı `/mobile/paper/*` uçları eklensin mi?
- TLS/token ve dinleme adresi (`127.0.0.1`) canlıda nasıl olsun?
- KILL_SWITCH/HALT dosyası oluşturulsun mu (şu an yok)?
- Kasa ana anahtarı OneDrive dışına taşınsın mı?
- 2FA kendi hesabında açılsın mı?
- Taker komisyon oranı hangisi olsun (%0,15 mi %0,20 mi)?
- Yerel backend DB `:memory:` mi, kalıcı `users/hsc_backend.db` mi?
- EXE imzalama yapılsın mı?
- Azure kapsamı açılsın mı (şu an kapsam dışı)?

## 10) Sonuç

Sistem **kağıt (paper) modda** çalışıyor: `/health` `paper_only=true`, `live_allowed=false`, `allow_real_orders: false`, KILL_SWITCH/HALT yok, gerçek emir yolu kapalı. Son tam pytest **3046 passed, 5 skipped, 0 failed**, flutter test **124 passed, 1 skipped**, debug APK derlemesi başarılı. İş 3'ün 10/10 maddesi ve İş 4'ün 4 panel açığı kapalı. Şu an **İş 4 kapanışı sonrası İş 5 son doğrulama belgesi** aşamasındayız; sonraki adım Hakan'ın karar bekleyen maddeleri ve AWS erişimi.
