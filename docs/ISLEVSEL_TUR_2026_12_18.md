# Otonom İşlevsel Tur — 2026-12-18

Kapsam: uygulamanın işlevsel açıkları; strateji ölçümü değil. Tur 2 commit'i `2757454` sonrası, dal `p0-edge-gate`. Yalnız gerçek kod/veri; sanal işlem yok, canlı emir yok, sır değeri commit/rapor/log dışı. Push/AWS/Azure yok. `allow_real_orders: false` (`config.yaml:195`), `keys/admin_master.key`, `users/aktif_parametreler.json` ve `users/KILL_SWITCH` dokunulmadı; ikisi yok.

## 1. Açık madde taraması (kanıt)

Kaynaklar: `docs/otonom_kuyruk.md`, `docs/DENETIM_2026_12_17.md`, `docs/KARAR_BEKLEYENLER.md`, `docs/TEST_KAPSAMI.md`, kod taraması.

| Aday | Kodda durum | Karar |
|---|---|---|
| Varsayılan giriş market mi? | `config.yaml:78` `entry_order_type: market`; `ui/entry_orders.py:54` eksik ayarda market | **Açık — kapatıldı (M1)** |
| `ui/fast_maker.py` çağıransız mı? | `step()` `ui/fast_maker.py:126-216`; `grep fast_maker` yalnız kendi dosyası + conftest state satırı; `docs/TEST_KAPSAMI.md` testi yok | **Açık — kapatıldı (M2)** |
| Kâr koruma (başabaş/kısmi kâr) | `ui/paper.py:213-231` yalnız yüzde takip stop; `fee_model.basabas_fiyat` (`ui/fee_model.py:105`) ve `quick_profit`/`olasilik_motor` korumaları ayrı modüllerde | **Açık (ana paper akışı) — kapatıldı (M3)** |
| Mobil onay denetimi fail-open | Eski `ui/mobil_onay.py:50-57` `except OSError: pass`; `docs/DENETIM_2026_12_17.md:109` aynı eksiği yazıyor | **Açık — kapatıldı (M4)** |
| Flutter çevrimdışı önbellek | `app/lib/core/chart_service.dart` yalnız okuyor (`_loadCachedData`); `cacheMarketData` çağrısı hiç yok; `offline_cache.dart` anahtarı `symbol_source` olduğu için her mum öncekini ezer; `main.dart:1276` grafik açılışı `main.dart:1705` önbellek açılışından önce | **Açık — kapatıldı (M5)** |
| Sırların düz metin saklanması | `.streamlit/secrets.toml` yok sayılmıyor ama içinde anahtar yok: `anahtar_kasasi.kasa_var()=True`, `duz_metin_var()=False`; kasa `ui/anahtar_kasasi.py:175-221`; `secrets_access.py:33-68` önce kasayı okuyor | **Zaten kapalı / doğrulandı** |
| Ortam panel kartı | `ui/ortam_kontrolu.py` `app_pages/sistem_durumu.py:241-264` içinden çağrılıyor; `tests/test_ortam_kontrolu.py` | **Zaten kapalı / doğrulandı** |
| Mobil emir onayı + acil durdurma | `app/lib/core/mobil_onay.dart`, `mobil_onay_screen.dart`, `acil_durdurma.dart`; `main.dart:1981,2013`; `app/test/mobil_onay_test.dart` | **Zaten var / doğrulandı** |
| Sunucu sağlık/deploy | `ui/deploy_checklist.py`, `scripts/hsc-saglik-kontrol.sh` var; dinleme adresi `launch_all.py:159,174` ve `launch_app.py:132` 0.0.0.0 | **Deploy/daemon ve dinleme adresi Hakan kararı — kod değiştirilmedi** |
| Boş/eksik değer gösterimi | `ui/format_tr.py:19-52` eksik/None için `—`/`∞`; `app_pages/hesabim.py:37-38,58` boş durum ve `—` gösterimi | **Zaten var / doğrulandı** |

## 2. Kapatılan maddeler

### M1 — Varsayılan giriş artık limit/post-only (maker)
- **Eksik kanıtı:** `config.yaml:78` (eski `market`), `ui/entry_orders.py:4,54` (eksik/boş ayar market'e düşüyordu). P0-71 testi `tests/test_p0_71_maker_giris.py:28-42` eski davranışı sabitliyordu.
- **Değişiklik:** `config.yaml:78` → `entry_order_type: limit`; `entry_limit_fallback: cancel` korundu (`config.yaml:80`). Eksik/geçersiz ayar için fail-safe `market` korundu (`ui/entry_orders.py:54-57`; `tests/test_p0_71_maker_giris.py:154-170`). `ui/entry_orders.py:4` belgesi güncellendi. `settings` verilmezse config okunur (`ui/entry_orders.py:41-53`); explicit boş `{}` eski override anlamını korur.
- **Etki:** Yeni girişler `post_only=True` limit fiyatıyla maker yolundan geçer; dolmazsa 30 sn sonra iptal (market fallback yok). Gerçek emir kapısı ve `allow_real_orders: false` değişmedi.
- **Test:** `tests/test_p0_71_maker_giris.py:28-44` config limit + `price_limit/post_only` doğrular; `tests/test_islevsel_tur_2026_12_18.py:12-18` config'i doğrular.

### M2 — `ui/fast_maker.py` artık çağrılıyor (varsayılan kapalı)
- **Eksik kanıtı:** `ui/fast_maker.py:126-216` `step()` tanımlı; repoda çağıran yoktu (yalnız `tests/conftest.py:338` state listesi).
- **Değişiklik:** `ui/fast_maker.py:35-45` `etkin()` eklendi; kapı `trading.fast_maker_enabled` ve yalnız `is True` (fail-closed). `config.yaml:172` varsayılan `false`. `ui/autonomous_scheduler.py:85-104` `fast_maker_tick()` eklendi ve döngüde çağrılıyor (`ui/autonomous_scheduler.py:137`). Kapı kapalıyken `step()` hiç çağrılmaz; açıkken bile emir yolu `order_gate`'ten geçer, `allow_real_orders=false` iken gerçek emir gitmez.
- **Test:** `tests/test_islevsel_tur_2026_12_18.py:21-37` kapalı/açık/hata yollarını doğrular.

### M3 — Kâğıt pozisyonda maliyet dahil başabaş stop + kısmi kâr
- **Eksik kanıtı:** `ui/paper.py:213-231` yalnız `trailing_stop_pct` hesaplar; `fee_model.basabas_fiyat` (`ui/fee_model.py:105-122`) kullanılmaz, kısmi kâr alanı yoktur.
- **Değişiklik (`ui/paper.py:218-266,299-304`):**
  - Pozisyonun `execution` türüne göre (yoksa muhafazakâr `taker`) tur maliyeti dahil `breakeven_price` hesaplanır; tepe `breakeven_price` üstüne çıkınca başabaş stop aktifleşir ve izleyen stop bu tabanın altına inmez.
  - Fiyat başabaş stopa düşerse `action="SAT"` ve "Başabaş stop tetiklendi (maliyet dahil ...)" gerekçesi üretilir.
  - Kısmi kâr seviyesi: hedef varsa `giriş + (hedef-giriş)/2`, yoksa `risk.partial_profit_pct` (varsayılan %5); tetiklenince `partial_take=true`, `partial_qty=qty/2`, gerekçe eklenir. `partial_taken` true ise tekrar önerilmez. (Gerçek kısmi satış emri gönderilmez; öneri/alan üretilir.)
- **Test:** `tests/test_islevsel_tur_2026_12_18.py:60-74`; mevcut takip stop testi `tests/test_bot_features.py:35-58` değişmeden geçer.

### M4 — Mobil onay denetimi fail-closed; acil durdurma çalışmaya devam eder
- **Eksik kanıtı:** eski `ui/mobil_onay.py:50-57` denetim yazımı `except OSError: pass`; `docs/DENETIM_2026_12_17.md:109` bunu açık risk olarak listeliyordu.
- **Değişiklik (`ui/mobil_onay.py:39-74,184-189,261-264,345-358`):**
  - `audit()` artık `OSError`'ı yutmaz (yazamazsa yükselir).
  - `approve()` ve `reject()` yan etkiden önce `_denetim_yazilabilir()` kontrolü yapar; yazılamıyorsa `{"ok": False, "reason": "denetim_yazilamadi"}` döner, onay/red kaydı değişmez, kağıt/gerçek emir çağrılmaz.
  - `emergency_stop()` KILL_SWITCH'i geri almaz; denetim yazılamazsa sonuca `audit_ok: false` koyar.
- **Test:** `tests/test_islevsel_tur_2026_12_18.py:77-100`; mevcut P0-66 testleri (`tests/test_p0_66_mobil_onay.py`) geçer.

### M5 — Flutter çevrimdışı grafik önbelleği gerçekten yazılıyor/okunuyor
- **Eksik kanıtı:** `app/lib/core/chart_service.dart:93-103` yalnız `_loadCachedData()`; `cacheMarketData` çağrısı yok. `app/lib/core/offline_cache.dart:194` anahtarı `symbol_source`; her yeni mum önceki kaydı eziyordu. `app/lib/main.dart:1276` grafik başlangıcı önbellek başlangıcından (`main.dart:1705`) önce çalışıyor.
- **Değişiklik:**
  - `app/lib/core/offline_cache.dart:157-166` `initialize({String? path})` (testlerde geçici dizin; üretimde aynı `initFlutter`); `:198` anahtar artık `symbol_source_timestamp` → mumlar birbirini ezmez.
  - `app/lib/core/chart_service.dart:101-104` önbellek servisini önce açar; `:122-146` her `price_update` mumunu `source='ws'` ile kalıcı önbelleğe yazar; `:163-166` önbellekten geri yüklerken eskiden yeniye sıralar.
- **Test:** `app/test/offline_cache_test.dart` (yeni, 1 test) iki mumun ayrı kaydedildiğini ve geri okunduğunu doğrular; `cd app && flutter test test/offline_cache_test.dart test/offline_queue_test.dart` → **+4: All tests passed!**

## 3. Çalıştırılan komutlar ve gerçek sonuçlar
- `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_islevsel_tur_2026_12_18.py tests/test_p0_71_maker_giris.py -q` → **11 passed in 2.95s**.
- Geniş regresyon: `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_p0_71_maker_giris.py tests/test_p0_71b_limit_takip.py tests/test_p0_72_kismi_dolum.py tests/test_config_sema.py tests/test_p0_23_paper_motoru.py tests/test_bot_features.py tests/test_p0_66_mobil_onay.py tests/test_islevsel_tur_2026_12_18.py -q` → **59 passed, 8 warnings in 45.42s** (EXIT=0; ilk denemede 1 test `settings={}` nedeniyle kırıldı, `settings=None` ile düzeltildi; nihai koşum temiz).

- `cd app && flutter test test/offline_cache_test.dart test/offline_queue_test.dart` → **+4: All tests passed!** (EXIT=0).
- `git diff --check -- <değişen 9 dosya>` → EXIT=0.
- Canlı servis yeniden başlatılmadı; `config.yaml` değişikliğinin canlıya alınması için servis yeniden başlatma gerekir.

## 4. Kalanlar / bekleyenler (bu tur kod değişikliği yok)
- Hakan karar bekleyenler (`docs/KARAR_BEKLEYENLER.md`): gerçek paraya geçiş / `allow_real_orders` açma, yield/parametre yayını, origin'e push, Azure, AWS kod senkronu ve servis yeniden başlatma, TLS/token'ın canlıda açılması, dinleme adresinin 127.0.0.1'e alınması, otomatik başlatma kaydı, KILL_SWITCH/HALT oluşturma, kasa anahtarını taşıma, 2FA açma. **Dokunulmadı.**
- Gerçek dağıtım betiği (sunucuya kurulum/servis başlatma) yok; yalnız yerel `ui/deploy_checklist.py` ve `scripts/hsc-saglik-kontrol.sh` var. Gerçek deploy karar bekliyor.
- Kısmi kâr `ui/paper.py` içinde öneri/alan olarak var; otomatik kısmi satış ve gerçek kısmi emir yolu bu turda bağlanmadı (paper motoru tek `kapat` çağrısı kullanıyor). Flutter çevrimdışı önbellek yalnız grafik mumlarını kapsıyor; kararlar/portföy önbelleği (`cacheDecisions`/`cachePortfolio`) hâlâ çağrısız.
- Arayüzde belgelenmiş "Kar/Zarar ↔ Kâr/Zarar" yazım tutarsızlığı (`docs/otonom_kuyruk.md:104`) düzeltilmedi.
- Delist geçmişi ve order-book/maker dolum verisi yok (Tur 2'den devam).
- Canlı/paper doğrulama yapılmadı; EXE tazelenmedi.
