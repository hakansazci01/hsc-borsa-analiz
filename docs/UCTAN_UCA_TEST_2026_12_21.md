# İş 4 — Uçtan uca çalışma testi ve kalan panel açıkları (2026-12-21)

## A) Bulgular ve düzeltmeler
| # | Bulgu | Dosya / neden | Düzeltme | Test |
|---|---|---|---|---|
| 1 | Giriş satırı rol göstermiyor ve 4 dile kapalı; misafir bayrağı giriş/çıkışta temizlenmiyordu. | `streamlit_app.py:447` sabit `f"**{user}** olarak giriş yapıldı…"`; `ui/session_persistence.py` misafirde `guest_read_only` bırakıyordu; login `guest_read_only` sıfırlamıyordu. | `session_persistence.oturum_bilgisi()` kullanıcı adı + rol (`admin_panel.role_of`) + 4 dilli metin üretir; login/çıkış bayrağı sıfırlar; restore kayıtlı oturumda bayrağı temizler. | `tests/test_is4_panel.py::test_oturum_satiri_kullanici_ve_rol_gosterir`, `::test_giris_misafir_bayragini_temizler` |
| 2 | `Dosya:` etiketi ham Türkçe. | `ui/mobile_install_panel.py` doğrudan `f"Dosya: …"`. | `i18n.m("Dosya: {p0} · {p1} MB · SHA256 {p2}…")`; `tr/en/de/ar` çevirileri eklendi. | `tests/test_is4_panel.py::test_dosya_etiketi_4_dil_tam` |
| 3 | Rehber modalı uzun metinleri çeviri katmanına girmiyordu; Türkçe metinde `watchdog/scheduler` kalıyordu. | `ui/guide_ui.py::tour/tip` ham `title/body/line` basıyordu; 8 adım ve 9 ipucu satırı sözlükte yoktu; `Adım`, `← Geri` sabitti. | `tour`/`tip` tüm başlık, gövde ve satırları `i18n.m` ile çevirir; 8 adım + 9 ipucu + modal etiketleri 4 dilde eklendi; Türkçe metin `bekçi/zamanlayıcı` oldu. | `tests/test_is4_panel.py::test_rehber_uzun_metinleri_4_dil_tam` |
| 4 | Ana ekran mobil kurulum paneli her açılışta geliyordu, kapatma yoktu. | `streamlit_app.py` `mobile_install_panel.render("main_entry")` koşulsuz çağrılıyordu. | `ui/mobile_install_panel.py` kişi başına `users/mobile_install_state.json` (`seen`/`dismissed`) tutar; `main_visible(user)` ilk oturumda bir kez açar; `render("main_entry")` kapıyı uygular; “Kurulum panelini kapat” düğmesi kalıcı kapatır; giriş ekranı paneli değişmedi. | `tests/test_is4_panel.py::test_mobil_kurulum_ana_ekranda_bir_kez_ve_kapatilabilir` |

## B) Uçtan uca test
### PC (yerel canlı)
- `launch_all.py` sonrası backend `:8010` HTTP 200 (`version` = HEAD), panel `:8501` HTTP 200; koruma turu artıyor; `allow_real_orders: false`; `users/KILL_SWITCH`, `HALT`, `aktif_parametreler.json` yok.
- Sayfalar: giriş, ana panel, akıllı panel, karar ekranı, kâr/zarar, ayarlar.

### API (yerel `:8010`, salt okunur + izole paper testi)
| Uç | Sonuç |
|---|---|
| `GET /health` | 200, `ok=true`, `paper_only=true`, `live_allowed=false`, `version` dolu |
| `GET /digest?limit=2` | 200, günlük özet alanları (`decisions`, `nogo_count`, `net_total`, `top_reason`) |
| `GET /portfolio` | 200, pozisyon özeti |
| `POST /mobile_auth/login` | doğru bilgi 200 + token; yanlış bilgi 401 |
| `POST /mobile_auth/verify`, `/mobile_auth/logout` | 200 doğrulama / 200 çıkış |
| `POST /auth/login` | 200 `ok=true/false` (aynı kimlik kaynağı) |
| `GET /mobile/onaylar`, `POST /mobile/onaylar/{id}/onayla`, `/reddet` | token yok 401, yetkisiz rol 403, özellik kapalı 403; admin onayı paper dolumu (`paper=true`, `real_sent=false`), reddetme iptal (`reddedildi`) |
| Uzaktan (`X-Forwarded-For`) `/digest`, `/portfolio`, `/mobile/onaylar` | token yok 401; `/health` 200 |
- API sözleşme testi: `tests/test_is4_api.py` (3 test, geçici kullanıcı/paper durumu ile gerçek FastAPI + paper_engine).
- Not: İstenen “paper emir verme/iptal, pozisyon listesi, günlük özet” akışı mevcut uçlarla doğrulandı: paper emir/iptal mobil onay akışı (`onayla`/`reddet`), pozisyon `paper_engine.ozet` + `/portfolio`, günlük özet `/digest`. Ayrı `/mobile/paper/*` uçları yoktur; kalan işlerde not edildi.

### Mobil (Flutter)
- `flutter test`: **124 passed, 1 skipped**.
- API adresi ayarlanabilir: `HostConfig` (`ip:port` / `https://tünel`) + Ayarlar ekranı; mevcut `host_config_test.dart` ve uygulama kodu doğrulandı.
- Giriş/ana panel/karar listesi/ayarlar akışı: mevcut `mobile_auth_test.dart`, `decisions_test.dart`, `widget_test.dart`, `host_config_test.dart` kapsamında; Flutter test tamamı yeşil.
- `flutter build apk --debug`: **BUILD_EXIT=0** — `app/build/app/outputs/flutter-apk/app-debug.apk` (Gradle assembleDebug 123,4 sn; Android SDK 36).

### Sunucu (AWS 13.60.38.51, yalnız salt okunur)
- SSH bağlantısı `ubuntu@13.60.38.51:22` denendi: **Connection timed out** (ağ/port erişimi yok). Kod senkronu, servis yeniden başlatma ve yazma yapılmadı; Azure'a dokunulmadı.

## C) Test özeti ve kalan işler
- Hedefli: `test_is4_panel.py` + `test_is4_api.py` + i18n/oturum/mobil panel paketi **97 passed**; API + mobil onay paketi **19 passed**.
- Tam pytest (`tests --ignore=tests/test_exe_embedding.py --ignore=tests/test_final_integrity.py`): **3046 passed, 5 skipped, 0 failed** — 1507.57 sn (25:07), `FULL_EXIT=0`.
- Kalan: AWS SSH erişimi sağlanınca salt okunur `/health`, servis ve log kontrolü; ayrı mobil paper emir/iptal uçları istenirse eklenmesi.
