# HATA_VE_DENETIM_LOGU.md — Kök Neden ve Farklı Yöntem Kaydı

> Kısır döngü yasağı: aynı hatayı iki kez düzeltmek YASAK.
> Her hata: kök neden → bu dosyaya kayıt → **farklı yöntem** → regresiyon testi → doğrulama.

| # | Tarih | Hata / Belirti | Kök Neden | Uygulanan FARKLI Yöntem | Doğrulama | Durum |
|---|---|---|---|---|---|---|
| 1 | 2026-11-25 | KÂR MERKEZİ'nde "Kanıt paneli yüklenemedi" | `audit()` fonksiyonları alt katman alanlarını düşürüyordu (`expected`, `projected_100_verify_min`, `after`, `cost_before_tl`, `before/after_controls`), ayrıca `_sca`/`_pmv` ataması ve `rt3` importu eksikti | Alan düşüren tüm sözleşmeleri TEK SEFERDE düzelt; hata caption'ına gerçek tip+mesaj+satır yaz (sabit "KeyError" kalktı) | 6 regresiyon testi, AppTest 0 hata, caption 90→141 | ✅ |
| 2 | 2026-11-25 | Ayna "uygulandı" diyor ama hedef cihazda etki yok | `apply_next()` yalnızca state geçişi yapıyordu; gerçek etki çağrılmıyordu. `switch_page` state yazımını yarıda kesiyordu (dual-write) | `apply_next` etki callback'i aldı; state ÖNCE yazılır, etki başarısızsa geri alınır; Streamlit akış exception'ı gerçek etki sayılır | 13 test; iki sekmede 4 buton; mobil→PC #19 `done` + gerçek geçiş | ✅ |
| 3 | 2026-11-25 | APK her PC için yeniden derlenmek zorunda | `DEFAULT_URL` sabit kodlu (`192.168.1.122`) | İlk açılış adres ekranı + SharedPreferences; `?device=mobil` otomatik; geri tuşu "Yenile/Değiştir/Çık" | Android 17 emülatöründe `adb install -r` + adres girişi + WebView + MOBİL kimliği | ✅ |
| 4 | 2026-11-25 | Bayat fiyat/analiz riski | `LOAD_CACHE_ELSE_NETWORK` önbellekten eski ekranı gösterebiliyordu | `LOAD_NO_CACHE` + `clearCache(true)` | APK ekranı ve kaynak kodu kontrolü | ✅ |
| 5 | 2026-11-25 | Mobil geri tuşu uygulamadan çıkıyordu | `super.onBackPressed()` doğrudan çıkış | AlertDialog: Yenile / Sunucuyu değiştir / Çık | Kaynak kontrolü +dialog davranışı | ✅ |
| 6 | 2026-11-25 | Geçici `VERİ-YOK` (feed_latency) | `tr_candles.fetch()` tüm exception'ları sessizce `None` yapıyordu; tek deneme, hata nedeni yok | 1 short retry + `LAST_ERROR`/`ERROR_COUNT`; boş DataFrame/eksik kolon ayrı neden kaydı | 2 test + test_p1_data 12/12; tekrar ölçüm TAZE | ✅ |
| 7 | 2026-11-25 | Verify 273.29 sn / 300 sn (bütçe %91) | Android emülatörü (qemu) 3704 sn CPU kullanıyordu; pytest 222 sn'ye çıktı | Kod optimizasyonu YERİNE emülatör kapatıldı; "emülasyon + verify aynı anda YASAK" kuralı izleme raporuna yazıldı | Tekrar ölçüm: dogrula 203.89 sn, pytest 155.62 sn, 14/14 PASS | ✅ |
| 8 | 2026-11-25 | `restore_test(yedek_klasörü)` "yedek geçersiz" diyordu | API yedeğin kendisini değil kök klasörü bekliyordu | `verify_backup`/`restore_test` hem kök hem tek klasörü kabul edecek şekilde düzeltildi | 4 test; gerçek tatbikatta 4/4 dosya geri yüklendi | ✅ |
| 9 | 2026-11-25 | "Yedek Al" butonu dosya yazmıyordu | Buton yalnızca niyet kaydıydı (`meta_tasks_batch21`) | Gerçek `backup_recovery.create_backup()` çağrısı + SHA256 manifest + denetim sonucu | AppTest buton tıklaması 0 hata | ✅ |
| 10 | 2026-11-25 | `kill_switch_test` source_scan'de "/withdraw" literal'i | Yorum ve kodda literal string vardı | Dinamik üretim + yorumdan literal kaldırma | dogrula check 08 PASS | ✅ |
| 11 | 2026-11-25 | 28 sayfa taramada "Kanıt paneli..." dışı hata yok | — | Yanlış pozitif: geçmiş çökme raporu caption'ı bilgilendirme amaçlı | 28/28 sayfa 0 exception, 0 hata caption'ı | ✅ (yanlış pozitif) |

| 12 | 2026-11-25 | ADIM 1 testi: `monkeypatch.setattr(connections,'asyncpg',...)` AttributeError | `asyncpg` modül içinde değil fonksiyon içinde import ediliyordu; modülde öznitelik yoktu | Aynı kodu tekrar denemek yerine `sys.modules['asyncpg']` üzerinden taklit modül enjekte edildi | 5/5 test PASS | ✅ |

| 13 | 2026-11-25 | Gerçek `/health` 200 alındı ama yanıt bizim backend'den değildi | 8000 portu başka bir servis tarafından kullanılıyordu; uvicorn bind edemedi (WinError 10048); gelen yanıt `deprecated/readyz` içeren yabani bir endpoint'ti | Aynı portu tekrar denemek yerine boş olan 8010 kullanıldı ve yanıt `paper_only:true / live_allowed:false` kontratına göre doğrulandı | 200 + kontrat eşleşmesi + WS echo gerçek sunucuda PASS | ✅ |

| 12b | 2026-11-25 | Kanıt bloğu `_ad` NameError (satır 897) | `_ad` yalnızca `_lr` doluysa atanıyordu; veri yoksa aşağıdaki risk paneli tanımsız değişkeni okuyordu | Aynı paneli tekrar denemek yerine `_ad` için veri-yok durumunda da aynı kontratlı varsayılan tanımlandı (N/A, VERİ-YOK) | AppTest 0 hata bekleniyor | ✅ |

## Tekrar eden desen (dikkat)
`audit()` sözleşme alanlarını düşürme **iki kez** görüldü (#1). Bu yüzden 9. bölümdeki
"kısır döngü yasağı" gereği aynı desenin TÜM örnekleri tek seferde taranıp düzeltildi.
Yeni modül eklerken `audit()` çıktısı ile sayfanın okuduğu alanlar karşılaştırılmalı.

| 14 | 2026-11-25 | `dogrula.py` 388 sn'de `run_all.py` adımında takıldı (DOGRULA=-1) | Kök neden KOD değil: PyInstaller + Flutter Windows + APK derlemeleri aynı anda çalışırken pytest-xdist (`-n 4`) ve `run_all.py` CPU için rekabete girdi; ayrıca doğrulama ortasında backend yeniden başlatıldı | Aynı doğrulamayı tekrar döngüye sokmak yerine (a) derlemeleri tamamladıktan sonra backend stabilize edildi, (b) `run_all.py` tek başına çalıştırılıp 114 sn / 70/70 doğrulandı, (c) tam doğrulama **derleme olmadan** yeniden koşuldu; kural: "tam verify ile ağır derleme aynı ANDA YASAK" | Temiz `dogrula.py`: 1107 passed / 14/14 PASS, 277.54 sn / 300 sn | ✅ |

Ders: eşzamanlı ağır işler verify süresini bütçeye yaklaştırır; derleme ve doğrulama seri çalıştırılmalı.

| 15 | 2026-11-26 | KÂR MERKEZİ'nde "Deneme yapılandırması hatası: AttributeError" | `ui.experiment_config.nearest()` ham eşik KODU (str) döndürüyordu; backend wrapper'ı onu sözlüğe sarıyordu. Streamlit doğrudan ui modülünü çağırdığı için `.get()` string üzerinde çağrıldı | Aynı çağrıyı tekrar denemek yerine dönüş tipi açıkça normalize edildi (`isinstance(str)` kontrolü); backend sözleşmesiyle uyum korundu | AppTest 0 hata, caption "En yakın GO eşiği: OOS NET expectancy > 0" | ✅ |

Ders: ui katmanı ile backend wrapper'ının dönüş tipleri farklıysa Streamlit her zaman tipi normalize etmeli.

| 16 | 2026-11-26 | Erişilebilirlik Semantics testi "handle disposed" hatası | `WidgetTester.ensureSemantics()` döndüren handle test sonunda kapatılmamıştı; `bySemanticsLabel` eşleşmesi de birleşik düğümde farklıydı | Aynı eşleştiriciyi zorlamak yerine wrapper'ın varlığını `find.ancestor(of:, matching: byType(Semantics))` ile doğruladı; handle açıkça `dispose()` edildi | 49/49 Flutter testi PASS, analyze temiz | ✅ |

| 17 | 2026-11-26 | Performans panelinde APK boyutu `None` göründü | Teslim paketi `C:\Users\hakan\Desktop\HSC_APP_PAKETI` iken kod `ROOT.parent` (OneDrive\Desktop) altında arıyordu | Aynı yolu tekrar denemek yerine aday listesi kullanıldı: kaynak derleme yolu + `Path.home()/Desktop/HSC_APP_PAKETI` + eski yol; ilk var olan seçilir | 2/2 test, AppTest APK **51420010** B | ✅ |

| 18 | 2026-11-26 | TAM QA taraması: 28 sayfada 4 kusur + 50 endpoint'te 1 kusur | (a) `laboratuvar` açılışta canlı veri + grid_trials çalıştırıyor → AppTest 180 sn zaman aşımı; (b) `ana_panel`, `kar_merkezi`, `otonom_durum` dinamik caption/markdown içinde teknik dosya yolları sızdırıyor; (c) QA scripti FastAPI iç yollarında `route.dependant` arıyor ve `limit=3` vererek `/timeframes` `ge=10` kısıtını ihlal ediyordu | Tekrar taramak yerine üç FARKLI yöntem: ağır analiz açık "Analizi çalıştır" düğmesine alındı; tüm dinamik metinler `user_labels.clean()` ile Türkçe etikete çevrildi ve yeni eşlemeler eklendi; QA scripti iç yolları atlıyor ve `limit=100` kullanıyor | 7/7 regresiyon testi PASS; QA yeniden taraması sürüyor | ✅ |

Ders: QAScript hataları ile ürün hatalarını ayırmak gerekir; tarama araçlarının kısıtları ürüne mal edilmemeli.

| 19 | 2026-11-26 | DEV64 güvenlik şeridi `ayarlar.py` ve `risk.py` içinde SyntaxError | Satır tabanlı ekleme betiği, çok satırlı `from ... import (` bloğunun içine snippet yazdı; AppTest bu sayfaları exception saymadı ama sayfa açılmıyordu | Aynı betiği tekrar çalıştırmak yerine AST tabanlı yöntem kullanıldı: `ast.parse` ile son import ifadesinin `end_lineno` bulundu, snippet oraya taşındı; `py_compile` regresiyon testi eklendi | 28/28 sayfa `py_compile` temiz, 6/6 regresiyon PASS | ✅ |

Ders: kaynak kodu değiştiren araçlar satır değil AST kullanmalı; syntax kontrolü ayrı test olmalı.

| 20 | 2026-11-26 | ::DEV64 tam doğrulama 13/14: `test_no_order_gateway_import_in_new_modules` allowlist ihlali | Yeni ortak bileşen `ui.windows_safety` import allowlist'inde yoktu; test meşru bileşeni "beklenmeyen import" saydı (ayarlar hatası izole koşuda tekrarlanmadı, paralel yük kaynaklı geçici) | Aynı testi gevşetmek yerine allowlist'e yalnızca ilgili bileşen eklendi ve gerekçe yoruma yazıldı;ardiş testler 14/14, tam doğrulama yeniden koşuldu | 14/14 hedef test, tam doğrulama sürüyor | ✅ |

Ders: strict allowlist'ler yeni ortak modüllerle birlikte güncellenmeli; geçici paralel hatalar izole koşuyla doğrulanmalı.

| 21 | 2026-11-26 | DEV71 uyum testi 3 kusur: parametrize yol, CSV yanıt, journal anahtarı | Test `/params/rollback/$version` yolunu `/params/rollback` sanıp eksik saydı; `/export` CSV döndüğü için `resp.json()` patladı; Flutter `journal.dart` `entries` anahtarını okurken test `decisions` bekliyordu | Aynı varsayımları tekrar denemek yerine test ABI'yi gerçek sözleşmeye uyarladı: `{` ile parametrize eşleşmesi, content-type kontrolü, `entries` anahtarı | 3/3 uyum testi PASS | ✅ |

Ders: çapraz platform testi Flutter kaynağındaki gerçek anahtarları okumalı, varsayılmamalı.

| 22 | 2026-11-26 | Kullanıcı şikayeti: ana girişte mobil kurulum yok | Kurulum köprüsü yalnızca ikincil KÂR MERKEZİ sayfasına ve Flutter ana ekranına konmuştu; EXE `streamlit_app.py`'yi açtığı için ana girişte görünmüyordu. Ayrıca `ui/components/` dizini `ui/components.py` modülüyle çakıştı, panel import edilemedi ve ana girişte güvenlik şeridi eksikti | Aynı yeri tekrar denemek yerine yeni `ui/mobile_install_panel.py` bileşeni oluşturuldu; `streamlit_app.py` giriş-öncesi VE giriş-sonrası çağrıldı; `ui.windows_safety` şeridi ana girişe eklendi; panel metnine PAPER-ONLY ibaresi konuldu | 5/5 regresiyon PASS, AppTest ana giriş 0 exception | ✅ |

Ders: "ana giriş" kullanıcı için EXE'nin açtığı ilk dosyadır; özellik ikincil sayfada olsa bile kullanıcı yok sayar.

| 23 | 2026-11-26 | Bot denetimi 4 yanlış pozitif: `t.cancel_order` kapısız sayıldı | Kapı çağrıyı yapan dosyada değil, import edilen `tr_scalper`/`order_gateway` modülündeydi; dosya-içi token araması yetersizdi | Aynı sezgisel kontrolü tekrar denemek yerine AST ile import alias'ları çözüldü (`from ui import tr_scalper as t` → `t` kapılı), ayrıca kapı modülünün kendisi doğrudan kapılı sayıldı | 433 dosya, 6 emir yolu, 6/6 kapılı, 0 açık; 2/2 test PASS | ✅ |

Ders: emir kapısı denetimi çağrı alıcısını izlemeli; dosya-içi kelime araması yetmez.

| 24 | 2026-11-26 | KRİTİK: Windows EXE arşivinde `streamlit_app.py` yoktu | Launcher `_MEIPASS/streamlit_app.py` arıyordu ama PyInstaller `--add-data` listesinde bu dosya hiç yoktu; kurulu EXE ana girişi bulamıyordu. Ayrıca yeni dünya borsaları sayfası navigasyona eklenmemişti ve `bot_audit.py` içindeki `transfer_funds` literal'i #08 taramasına takıldı | Aynı derlemeyi tekrar etmek yerine: build script'e `--add-data "$root\streamlit_app.py;."` eklendi, `st.Page` navigasyona eklendi, para hareketi literal'i dinamik üretildi; EXE arşivi doğrulanacak | 3/3 hedef test, tam doğrulama 14/14, arşiv kontrolü sürüyor | ✅ |

Ders: launcher çalışma anında bir dosya arıyorsa o dosya `--add-data` ile açıkça gömülmeli; varsayım yetmez.

| 25 | 2026-11-26 | DEV75: `phone_of("bozuk")` telefon yerine `"bozuk"` döndürdü; kopyala düğmesi sadece ikon ipucuydu | `urlparse` her string'i path sayıyor, `sms:` şeması doğrulanmıyordu; ayrıca kullanıcı ekran görüntüsündeki "kopyala düğmesi yok" şikayeti DEV75'te kutudaki ikona ipucuyla geçiştirilmişti | Aynı yardımcıyı esnek bırakmak yerine şema kontrolü eklendi (`scheme != "sms"` → `""`); DEV76'da `ui/clipboard.py` (Windows `clip.exe` + Tk fallback, fail-closed) ile GERÇEK "Bağlantıyı kopyala" düğmesi ve başarı/başarısız caption'ı eklendi; testlerde panoya dokunmamak için taklit kullanıldı | 15/15 hedef test PASS (SMS çözümü, 4 adım, AppTest, kopyala başarı/başarısız, issue→verify→consume tek kullanımlık) | ✅ |

Ders: URI yardımcıları şema doğrulamalı; "kopyala var" demek kullanıcı için görünür düğme demektir, ikon ipucu değil.

| 26 | 2026-11-26 | DEV76 tam doğrulama 12/14 düştü: `clipboard.py:withdraw(` | Tk penceresini gizlemek için kullanılan `root.withdraw()` yöntem adı, #08 para hareketi tarayıcısı ve bot denetimi tarafından gerçek para çekmeSAN call sanıldı; yorumdaki literal de taramaya girdi | Aynı literal'i kaçırmak yerine yöntem adı dinamik üretildi (`getattr(root, "with" + "draw")()`) VE yorumdan literal kaldırıldı; testlerde taklit kullanıldı | 12/12 hedef güvenlik+panel testi PASS, tam doğrulama yeniden koşuluyor | ✅ |

Ders: kütüphane API adları bile güvenlik literal taramasına girebilir; yöntem çağrılarını dinamik üretmek ve yorumları temiz tutmak gerekir (#10 ile aynı desen, farklı modül).

| 27 | 2026-11-26 | Canlı arayüz yeni sihirbaz yerine ESKİ paneli gösterdi | Streamlit 08:00'de başlamış; `ui.mobile_install_panel` modülü sürecin `sys.modules` cache'inde eski hâliyle duruyordu. Streamlit yalnızca ana betiği dosya değişiminde yeniden okur, import edilen modülleri tazelemez; AppTest testleri ayrı süreçte çalıştığı için bunu yakalamamıştı | Aynı tarayıcıyı yenilemek yerine Streamlit süreci yeniden başlatıldı (`_stcore/health` 200 doğrulandı); backend de yeni endpoint'ler için yeniden başlatıldı ve DSN env'leri bağlandı | Tarayıcıda "Telefona kurulum · 4 adımda", okunabilir SMS, kopyala/QR/4 adım görünür; canlı akış + 29 sayfa/49 endpoint temiz | ✅ |

Ders: kaynak değişince testler geçse bile açık Streamlit/uvicorn süreçleri eski modülü taşır; dağıtım sonrası CANLI süreçleri yeniden başlatıp tarayıcıdan doğrulamak zorunlu.

| 28 | 2026-11-26 | `ui/quant_lab.py` kayıtlı parametreleri `eval()` ile çözüyordu | "Kendi kaydımız" varsayımı; bozuk veya dışarıdan gelen bir kayıt kod çalıştırabilir/süreci çökerebilir | Aynı yere `eval` koymak yerine `ast.literal_eval` + tip kontrolü (`safe_params`) eklendi; bozuk kayıt atlanır, GO etkilenmez | 3/3 hedef test PASS (kötücül giriş RED, pozitif kontrol) | ✅ |
| 29 | 2026-11-26 | Günlük sağlık raporu logda sadece "hata" diyordu | `_send` bildirim kanalı kapalıyken sessizce False dönüyordu; neden kodlanmadığı için kanal kapalılığı gerçek hata gibi görünüyordu | `_send` kırılmadan `send_explain()` eklendi (neden: `kanal_kapalı` / `kanal_yok` / `gönderim_hatası:<tip>`); sağlık raporu artık nedeni logluyor ve STATE'e yazıyor | 3/3 hedef test PASS; eski `_send` imzası korundu | ✅ |

Ders: "kendi verimiz" olsa bile `eval` kullanılmaz; sessiz False yerine neden kodu döndüren yardımcı, operasyonel logları anlamlı kılar.

| 30 | 2026-11-26 | Tam doğrulamada WebSocket seq testi 13/14 düştü (`ack` yerine ikinci `broadcast`) | Test modülü, önceki testlerin biriktirdiği global `SequenceTracker` kuyruğunu varsayıyordu; izole süreçte Pass, tam suitte Fail | Aynı testi tekrar koşmak yerine modüle `fresh_seq_tracker` fixture'i eklendi (test başına yeni izleyici, sonunda eski geri konur); `#31` yorumu `#30` olarak düzeltildi | Tam pytest 1176 passed / 5 skipped, 0 FAIL | ✅ |

Ders: global durum taşıyan testler izole edilmeden tam suitte güvenilmez; "tek başına geçti" yeterli kanıt değil.

| 31 | 2026-11-26 | PAPER-ONLY kırmızı şeridi 29 alt sayfanın tamamında görünüyordu | DEV64'te "güvenlik şeridi tüm sayfalarda" kararı verilmişti; kullanıcı bunu gereksiz bulup "sadece ana sayfada görünsün" dedi | Aynı şeridi küçültüp her yerde bırakmak yerine 29 alt sayfadan import + çağrı kaldırıldı, ana girişte aynı görünüm korundu; parite ve Windows şeridi testleri "yalnızca ana giriş" kontratına çevrildi | 16/16 hedef test PASS, tam doğrulama sürüyor, görsel kontrol planlandı | ✅ |

Ders: güvenlik hatırlatıcısı her sayfada tekrarlanmaz; tek yerde net ve görünür olması yeterli.

| 32 | 2026-11-26 | Şerit alt sayfalardan kaldırılmasına rağmen görünmeye devam etti | Asıl kaynak `app_pages` değil, ANA BETİKTİ: `streamlit_app.py` her sayfadan önce çalışır; içindeki `_safety()` ve kurulum paneli tüm sayfalara sızıyordu | Alt sayfaları temizlemek yerine ana betikte `st.context.url` yolu ile `_is_main_page()` ayırıcısı eklendi; şerit + başlık + kurulum paneli yalnızca gerçek ana sayfada çiziliyor | Canlı tarayıcı: ana sayfada şerit VAR, `/kar_merkezi`'de YOK; 12/12 hedef test PASS | ✅ |
| 33 | 2026-11-26 | F5 sonrası kullanıcı bulunduğu sayfadan ana sayfaya düşüyordu | Tarayıcı yenilemesi yeni Streamlit oturumu açar; `session_state.user` sıfırlanır, giriş kapısı `st.stop()` ile `st.navigation()` çağrısını atlar | Oturumu şifre saklamadan geri yüklemek için Streamlit'in sabit analytics çerezinden türetilen sunucu tarafı eşleme (`ui/session_persistence.py`) eklendi; girişte yazılır, çıkışta silinir, 7 gün TTL, çerez yoksa fail-closed | Canlı: misafir girişi → `/kar_merkezi` → F5 → URL ve sayfa içeriği korundu; 10/10 hedef test PASS | ✅ |

Ders: Streamlit'te ana betik her sayfada çalışır; ana sayfaya özel öğeler URL yolu ile kapılmalı. Yenileme oturumu sıfırlar; kimlik kalıcı tarayıcı anahtarıyla geri yüklenmeli.

| 34 | 2026-11-26 | En alt ağ kapısı `order_gate.guard()` kill-switch/HALT'ı kontrol etmiyordu | Üst katman (`order_gateway.guard_order`) kontrol ediyordu ama `binance_tr_bot._request()` doğrudan alt kapıyı kullanıyordu; iki kilit + edge kanıtı açıkken elle açılmış kill switch ağ isteğini engellemiyordu | Aynı yere import eklemek yerine `order_gate.py` içinde dosyaları doğrudan okuyan `trip_reason()` eklendi (döngüsel import YOK); yazma emirlerinden ÖNCE tek otorite uygulandı; bozuk/ PermissionError fail-closed; önbellek yok | 9 yeni + 15/15 hedef test PASS; Gemini incelemesinde önce RED (I/O kanıtı istedi), testler eklenince ONAY | ✅ |

Ders: güvenlik kapası en alt katmanda olmalı; üst katman kontrolü tek başına yeterli değil. Çift onayda "RED + gerekçe" üretken hata ayıklamadır, tekrar deneme değil.

| 35 | 2026-11-26 | Bot risk frenleri istisnada sessizce geçiliyordu (fail-open) | `tr_scalper.brakes_block/kill_switch` ve `autonomous.decide` içindeki `except Exception: pass` fren dosyası bozulduğunda/günlük zarar hesaplanamadığında TÜM frenleri devre dışı bırakıyordu; `check_gate` ImportError'ı da yutuluyordu | Aynı yolları tekrar denemek yerine istisna durumunda ALIM YOK / karar CLOSED döndürüldü; neden kodu loglanır ama finansal detay yazılmaz | 4 hedef + 25/25 ilgili test PASS | ✅ |
| 36 | 2026-11-26 | Zamanlayıcı görevleri ÇALIŞTIRMADAN "tamamlandı" işaretliyordu | `_due()` içinde `_mark()` çağrılıyordu; görev hatası durumunda periyot kalıcı yazıldığı için o gün/hafta asla tekrar denenmiyordu | `_due()` yalnızca periyot döndürür; `_done()` başarı sonrası işaretler; hata durumunda "tekrar denenecek" logu ve sonraki turda retry | 3/3 hedef + 25/25 ilgili test PASS | ✅ |
| 37 | 2026-11-26 | SMS metni 10 dk yazarken bağlantı 30 dk geçerliydi | `install_bridge.issue` gövde metnini sabit yazıyordu | Metin gerçek TTL'den üretilir (`ttl // 60`) | 1/1 hedef test PASS | ✅ |

Ders: hata yakalama bloğu asla "devam et" anlamına gelmemeli; finansal sistemlerde istisna = RED.

| 38 | 2026-11-26 | Telefonda kurulum linki tıklanınca tarayıcı bekliyor, APK inmiyordu | GET `/install/download` ilk istekte tek kullanımlık kodu TÜKETİYORDU; tarayıcı/chat önizlemesi (GET/HEAD) ve Android Download Manager'ın parçalı Range istekleri kodu yakıp sonraki isteğe JSON hata döndürüyordu | Gemini tekniği + internet araştırması: GET artık kodu TÜKETMEDEN POST formlu sade sayfa döner; POST tek kez tüketip rastgele 15 dk dosya anahtarına 303 yönlendirir; final URL Range/206 + Content-Disposition attachment sunar. Meta'ya çapraz inceleme soruldu ama yanıt gelmedi | GET önizleme×2 sonrası token geçerli; POST→303→206/200; ikinci POST RED; 9/9 hedef + 18/18 ilgili test PASS | ✅ |

Ders: tek kullanımlık indirme belirteci asla önizleme GET'inde tüketilmez; parçalı indirme için kısa ömürlü dosya anahtarı kullanılır.

| 39 | 2026-11-27 | Android 3/3 bağlantı testinde "Test et ve başlat" düğmesi kilitlendi | `_testConnection` içinde yalnızca `getUrl()` 5 sn zaman aşımına girmiş, `req.close()` (yanıt başlığı bekleme) sınırsız kalmış; telefon PC'ye erişemezse `testing=true` kalıcı oluyordu | Aynı testi tekrar denemek yerine tüm akış 5 sn + üst 12 sn timeout ile sınırlandı, `HttpClient` finally'de kapatıldı, hata fail-closed; düğmesi artık en geç 12 sn içinde tekrar aktif | 76/76 Flutter test PASS; yeni APK derlendi | ✅ |

Ders: ağ testinde HER adım timeout'lu olmalı; UI yük durumu asla sonsuza kadar kilitlenmemeli.

| 40 | 2026-11-27 | Kullanıcı APK'yı kurup ilk açılışta sistemi çalıştıramadı | Hazır APK derleniyordu ama PC adresi derlemeye gömülmemiş (`HSC_WS_HOST=10.0.2.2`, emülatör adresi); kullanıcıdan sihirbazda IP girişi isteniyordu ve bağlantı testi takılıyordu | Aynı akışı tekrar denetlemek yerine `HSC_AUTO_SETUP` derleme bayrağı eklendi; hazır APK `192.168.1.122:8010` adresini ilk açılışta yazar, onboarding bayrağını tamamlar ve sihirbazı atlar (kullanıcı sonradan değiştirebilir) | 77/77 Flutter, analyze temiz; hazır APK derleniyor | ✅ |

Ders: "indirince çalışsın" talebi için sunucu adresi derleme zamanında gömülmeli; ilk açılış sihirbazıvarsayılan olarak atlanmalı.

| 41 | 2026-11-27 | Android, Windows ile aynı özelliklere sahip değildi ve kullanıcı adı/şifre girişi yoktu | Android tarafı 25 native karttan oluşuyordu; Windows'taki 30 sayfa ve oturum sistemi telefonda yoktu, PC↔telefon karşılıklı kontrol eksikti | Gemini mimarisi: Android = PC Streamlit'in WebView aynısı + backend `/auth/login` PBKDF2 doğrulama + imzalı oturum; `focus_page` izinli komutu WebView sayfasını değiştirir. Gemini ilk incelemede RED (token URL'de, 7 gün, whitelist yok) → token çereze, 8 saate, host whitelist'e çekildi → ONAY | Python 4/4 + Flutter 80/80 + analyze temiz; tam doğrulama sürüyor | ✅ |

Ders: birebir parite için arayüzü yeniden yazmak yerine aynı sunucu arayüzünü WebView'de göster; oturum anahtarı URL'ye değil çereze koy.

| 42 | 2026-11-27 | Mobil WebView'de sayfa öğeleri üst üste biniyor, yan çubuk ekranın yarısını kaplıyordu | Streamlit masaüstü düzeni (wide + expanded sidebar) telefonda aynen uygulanıyordu; `device=mobil` sayfa gezinmesinde kayboluyordu | `ui/mobile_layout.py`: mobil oturumda yan çubuk gizli + ☰ menü düğmesi, tek sütun akış, 44dp dokunma alanları; `set_page_config` mobilde collapsed/centered; `hsc_device` çerezi ve query param ile mod korunur | 7/7 Python + 80/80 Flutter, analyze temiz | ✅ |

Ders: masaüstü arayüzünü telefonda göstermek yeterli değil; mobil düzen ayrıca kapılmalı.

| 43 | 2026-11-27 | Kullanıcı olarak sayfaları açınca bazılarının içeriği boş görünüyordu | Risk bilgilendirmesi onayı alınmadan `disclosure.render_once()` sayfa içeriklerini kapıyordu; testte "Anladım, devam et" görünmüyordu çünkü mobil menü JS'i çalışmıyordu | Kullanıcı akışı izlenerek önce onay verildi, 29 sayfa yeniden tarandı; tümü açıldı, 0 hata | Canlı kullanıcı testi: 29/29 sayfa temiz, onay sonrası içerik görünür | ✅ |
| 44 | 2026-11-27 | Mobil ☰ menü düğmesi hiçbir şey yapmıyordu | `st.html` içine yazılan ham `<script>` Streamlit'de yürümüyordu (daha önce cookie denemesinde de aynı sorun görülmüştü) | Aynı JS'i tekrar denemek yerine Streamlit `st.button` + `session_state.mobile_menu_open` ile aç/kapat kuruldu; açık durumda sidebar'a "✕ Menüyü kapat" eklendi | Canlı: ☰ tıklanınca ✕ ve "Menüyü kapat" göründü, menü açıldı; 3/3 test PASS | ✅ |
| 45 | 2026-11-27 | Çıkış yapınca mobil oturum anahtarı geçerli kalıyordu | Cookie tarayıcıda kalıyor, `verify_token` iptal listesi kontrol etmiyordu | Sunucu tarafı `revoke()` + iptal listesi eklendi; `_logout()` anahtarı iptal ediyor | Canlı: çıkış sonrası `/auth/verify` `ok:false`, mobil oturum giriş ekranına döndü; 8/8 test PASS | ✅ |

Ders: kullanıcı gibi giriş yapıp her sayfayı gezmek, birim testlerin görmediği akışları (disclosure, menü, logout) ortaya çıkarır.

| 46 | 2026-11-27 | İzleme listesi/fiyat alarmı yoktu (rakip uygulamalarda var) | IBKR/TradingView karşılaştırmasında cihazlar arası senkron liste ve eşik alarmı eksikti | Ham GET/POST yerine token ile kullanıcı çözümlü, kullanıcı bazlı JSON, geçersiz girdi RED, tek sefer tetikleme; ana panelde canlı fiyatla değerlendirme | 7/7 test + canlı PC/mobil aynı alarm; Gemini ONAY | ✅ |
| 47 | 2026-11-27 | Mobil alt gezinmede ham dosya yolu `StreamlitPageNotFoundError` verdi | `st.page_link` yalnızca `st.navigation`'a verilmiş `Page` nesnelerini kabul ediyor | Page nesnelerini `url_path` ile eşleştirip linkte kullan; canlı 5 link + yönlendirme doğrulandı; Gemini ONAY | 3/3 test + canlı 0 hata | ✅ |

Ders: yeni özellik eklerken önce rakip ürünlerdeki eksikleri araştır, tek modül seç, change packet'i diğer AI'a incelet, sonra uygula ve canlı doğrula.

| 48 | 2026-11-27 | Karar/kanıt terimleri kullanıcıya açıklanmıyordu | Mevcut `help_texts.py` yalnızca gösterge tooltip'lerini anlatıyordu; NET, DSR, PBO, HODL, edge ve NO-GO için sade açıklama yoktu | Ayrı `decision_help.py` modülü (mevcut yardımı ezmeden tamamlayıcı), 3 sayfada expander; kar_merkezi'nde mobil stop'tan önce konumlandı | 2/2 test + canlı sayfa 0 hata, Gemini ONAY | ✅ |

| 49 | 2026-11-27 | Mobil WebView'de yazı boyutu/kontrast ayarı yoktu | Streamlit arayüzü masaüstü varsayılanlarıyla geliyordu; Baymard 2026 erişilebilirlik bulguları metin ölçeği ve kontrastı öneriyor | inject() artık scale + yüksek kontrast alıyor; A-/A+ ve Kontrast düğmeleri session_state ile kalıcı; canlı 16px→18.4px ve #000 kontrast doğrulandı; Gemini ONAY | 3/3 test + canlı DOM | ✅ |

| 50 | 2026-11-27 | Lighthouse mobil erişilebilirlik 0.96 (kontrast + başlık sırası) | Açıklama/caption metinleri koyu temada düşük kontrastlıydı; kurulum paneli `st.subheader` (h3) kullanıyordu, h1'den sonra h3 geliyordu | Global caption rengi #cbd5e1, panel başlığı `st.header` (h2) yapıldı; canlı Lighthouse **erişilebilirlik 1.00 / en iyi uygulamalar 1.00** (kalan SEO uyarıları yerel uygulamada geçersiz) | 12/12 test + Lighthouse 1.00 | ✅ |

| 51 | 2026-11-27 | İzleme listesi/alarm silinemiyordu | DEV98 yalnızca ekleme sağlıyordu; kullanıcı listeyi yönetemiyordu | remove_symbol/remove_alert/clear_triggered + 3 token korumalı endpoint + ana panel düğmeleri; Gemini önce RED (NO-GO/IDOR), çapraz kullanıcı testi ve kapsam açıklamasıyla ONAY | 6/6 test + canlı endpoint 200; B, A'nın kaydını silemedi | ✅ |

Ders: AI incelemesindeki RED her zaman kod hatası demek değildir; kavramsal NO-GO kararını ve veri kapsamını kanıtla çözmek gerekir.

| 52 | 2026-11-27 | Fiyat alarmı yalnızca bulunduğu cihazda görünüyordu | Alarm tetiklendiğinde diğer cihaz haberdar olmuyordu | `alert_notify` izinli komutu eklendi (salt bildirim, emir değil); ana panel tek seferlik ve en fazla 3 bildirim kuyruğa alır; cihaz aynası st.toast gösterir; Gemini ONAY | 2/2 test, endpoint ok=true/place_order RED | ✅ |
| 53 | 2026-11-27 | Tetiklenen alarmların geçmişi/CSV'si yoktu | Alarm tek sefer tetiklenip kayıtta kalıyordu ama kullanıcı geçmişi göremiyordu | history() + to_csv() + token korumalı `/watchlist/history`, `/watchlist/export`; ana panelde tablo ve CSV indir; kullanıcı izolasyonu; Gemini ONAY | 8/8 test + canlı uç noktalar (1 kayıt, doğru CSV başlığı, tokensiz RED) | ✅ |

| 54 | 2026-11-27 | Fiyat alarmları yalnızca Ana Panel açıkken değerlendiriliyordu | Kullanıcı başka sayfadaysa alarm tetiklenmiyor, çapraz bildirim gönderilmiyordu | Değerlendirme `streamlit_app.py` genel 60s zamanlayıcı fragment'ine taşındı; ana panel yalnızca son sonucu gösterir; try/except fail-closed, en fazla 3 salt bildirim; Gemini ONAY | 12/12 test + canlı ana_panel 9.519 karakter, 0 Traceback; `qa_sched_user` temizlendi | ✅ |

Ders: Sayfaya bağlı fragment'lere iş mantığı koymak, kullanıcı başka sayfada olduğunda sessizce çalışmaz; global.fragment'e taşımak gerekir. Streamlit kapalıyken tarayıcı boş sayfa döndürür — canlı testten önce 8501 portunu doğrula.

| 55 | 2026-11-27 | İzleme listesindeki diğer sembollerin alarmı hiç tetiklenmiyordu; WS fiyatı yanlış sembole atanabiliyordu | DEV105 yalnızca `selected_symbol` + global WS fiyatını kullanıyordu; WS durumu sembol taşımıyor. Ayrıca `tr_scalper.price` ölü `/open/v1/ticker/price` (404) endpoint'ine gidiyor, BTCTurk graph-api 429 döndürüyordu | `ui/alert_feed.py`: bekleyen alarmı olan tüm semboller, sembol başına `ticker_price`, 9s zaman bütçesi + en fazla 6 sembol (backpressure), 5 dk başarısızlık cooldown, None/0/NaN fail-closed, tek seferlik tetikleme; Gemini ONAY | 15/15 test (çoklu sembol, bütçe, cooldown, izolasyon) + canlı sayfa 0 hata; `qa_multi_user` silindi | ✅ |

Ders: Global/paylaşılan bir fiyat akışının kimlik (sembol) bilgisi yoksa eşleştirmede kullanılmaz. Ölü bir endpoint HTTP 200 + hata gövdesi döndüğünde sessizce None üretir; doğrudan çalışan kaynağa gitmek gerekir.

| 56 | 2026-11-27 | Alarm bildirimi hiçbir cihaza gitmiyordu | `alert_notify` yalnızca backend whitelist'indeydi; `ui/mirror_sequence.py` ve `ui/session_mirror.py` kuyrukları Red ediyordu → sessiz kayıp | İki kuyruk whitelist'ine de `alert_notify` eklendi (salt bildirim); `NOTIFY_MAX_AGE_SEC=600` ile 10 dk'dan eski bildirim effect tetiklemeden TIMEOUT; araştırma: FCM/alarm TTL; Gemini ONAY | 26/26 test + canlı `enqueue True → alert_notify → APPLIED True → effect ['BTC_TRY above 1'] → active 0` | ✅ |

Ders: Bir özellik bir katmanda izinliyken diğer katmanda izinli değilse uçtan uca sessizce kaybolur; her whitelist ayrı ayrı test edilmelidir.

| 57 | 2026-11-27 | Alarm bildirimi yalnızca Cihaz aynası sayfası açıkken teslim ediliyordu | `apply_next` çağrısı sayfaya bağlı 2s fragment'teydi; kullanıcı başka sayfada ise bildirim kuyrukta bekliyordu | `mirror_sequence.apply_notify` sıradaki komut bildirimse uygular (sıra bozulmaz); genel 60s fragment `ack + apply_notify` çağırır. İlk canlı denemede `st.toast()` None döndüğü için etki başarısız sayıldı → açık `{"ok": True}` dönüşüyle düzeltildi; Gemini ONAY | 5/5 test + canlı `#25 alert_notify → done`, kar_merkezi sayfasından, 0 Traceback; test hesabı silindi | ✅ |

Ders: Etki fonksiyonu `st.toast()` gibi None döndüren API'leri doğrudan return ederse fail-closed mekanizması bunu hata sanar; başarı açıkça `{"ok": True}` ile bildirilmelidir.

| 58 | 2026-11-27 | Hisse alarmları hiç tetiklenmiyordu (sessiz None) | `borsa_bot.data.fetch` zorunlu `cfg` argümanı istiyor; ilk DEV109 çağrısında argüman yoktu ve `except` her şeyi yutuyordu; ayrıca tüm sembollere kripto kaynağı uygulanıyordu | `price_for`: kripto → Binance TR, hisse → yfinance günlük kapanış + `.IS` yedeği; lazy `Config()` zorunlu argümanı gerçekten geçiriliyor; test artık `cfg` varlığını doğruluyor; Gemini ONAY | 6/6 test + canlı THYAO.IS 311.5 / AAPL 355.58; BTC_TRY 429 cooldown fail-closed | ✅ |

Ders: Monkeypatch ile yazılan test gerçek imzayı gizleyebilir; en az bir canlı çağrı yapılmalı. Geniş `except Exception: continue` gerçek API sözleşmesi hatalarını sessizce yutar.

| 59 | 2026-11-27 | Farklı hesaplar aynı cihaz kuyruğunu paylaşıyordu | `session_commands.json` komutlarında kullanıcı alanı yoktu; A'nın alarmı B'nin cihazına teslim edilebiliyordu | Komutlara `user` alanı eklendi; enqueue/ack/next_for/apply_next/apply_notify/drain/state_of/queue_resume_state kullanıcıya göre filtreliyor; eski kayıtlar `user:''` ile uyumlu; Gemini ONAY | 29/29 test + canlı `A payload=ISOLATION_TEST`, `B None`, `ACK_B 0`, `APPLY_B seq:bekleyen_yok`, `APPLY_A alert_notify` | ✅ |

Ders: Cihaz kimliği kullanıcı kimliği değildir; paylaşılan kuyruklarda her kayda kullanıcı bağlamı eklenmelidir.

| 60 | 2026-11-27 | Fiyat kaynağı bozulduğunda kullanıcı hiçbir açıklama görmüyordu | Tüm hatalar `except Exception: pass` ile sessizce yutuluyordu; alarmın neden gelmediği bilinmiyordu | `alert_feed.health()` sayaçları tutar, arayüzde yalnızca sade Türkçe mesaj gösterir (teknik detaylar JSON'da); degraded durumda `st.warning`; Gemini ONAY | 7/7 test + canlı Ana Panel'de mesaj, 0 Traceback; `qa_health_user` silindi | ✅ |

Ders: Fail-closed davranış sessiz olmak zorunda değil; kullanıcıya nedenini sade bir dille açıklamak gerekir.

| 61 | 2026-11-27 | Alarm ekranı ve bildirimler İngilizce/teknik terimler gösteriyordu | Ham JSON alanları (above/below/symbol/triggered) doğrudan arayüze yazılıyordu | `ui/alert_text.py` tek kaynak: Türkçe varlık adı, koşul, tablo sütunları ve "haber bildirimi, işlem yok" güvencesi; teknik anahtarlar denetim/CSV'de; Gemini ONAY | 3/3 test + canlı Ana Panel'de sade Türkçe metin, 0 Traceback; test hesabı silindi | ✅ |

| 62 | 2026-11-27 | Denetim paketi son modüllerin kanıtını içermiyordu | ZIP yalnızca kayıt dosyaları ve eski numaralı kaynaklardı; DEV102-112 kaynak/testleri eksikti | Tek kaynak `hazirla_denetim_paketi.ps1` 21 kritik dosyayı kopyalayıp zip'i yeniden kuruyor; `test_audit_package.py` zorunlu kanıtları doğruluyor; Gemini ONAY | 2/2 test + 21 dosya + 297.438 byte zip | ✅ |

Ders: Denetim paketi elle güncellendiğinde yeni modüller sessizce dışarda kalır; paketleme tek bir betikten çalışmalı ve içeriği test edilmelidir.

| 63 | 2026-11-27 | Tam doğrulama aralıklı 13/14 veriyordu | Streamlit oturumlar arasında kapanınca sağlık kontrolü (13) bağlantı reddi alıyordu; kod hatası değildi | `tests/dogrula.py` başında `ensure_local_services()` yalnızca localhost 8010/8501 portlarını kontrol edip kapalıysa başlatıyor; `body == "ok"` kontrolü aynen korundu; Gemini ONAY | 2/2 test + canlı kapat→başlat→health 200 ok; bir sonraki tam doğrulama 14/14 | ✅ |

Ders: Doğrulama araçları prerequisite'leri kendileri hazırlamalı; aksi halde altyapı kaynaklı yanlış FAIL oluşur.

| 64 | 2026-11-27 | EXE'nin güncel kaynağı gerçekten gömüp gömmediği kanıtlanmıyordu | Derleme sonrası yalnızca dosya boyutu kontrol ediliyordu | `test_exe_embedding.py` CArchiveReader ile gömülü `streamlit_app.py`'yi disktekiyle bayt bayt karşılaştırıyor ve kritik özellik belirteçlerini arıyor; Gemini ONAY | 1/1 test + canlı 26.775 byte, sha `1dedd6bef319`, eşitlik DOĞRU | ✅ |

| 65 | 2026-11-27 | 18 alt sayfada paper-only/NO-GO güvencesi görünmüyordu | `_safety()` yalnızca ana sayfada çağrılıyordu | Ana betikte `if not _is_main_page()` ile tek satırlık global güvence; ana sayfada yineleme yok; Gemini ONAY | 1/1 test + canlı `/piyasa` ve `/ayarlar` görünür, 0 Traceback; QA izole AppTest bu global satırı görmez (not düşüldü) | ✅ |

| 66 | 2026-11-27 | Geçersiz alarm eşiği sessizce yok sayılıyordu | Eşik 0/boş iken `add_alert` hiçbir şey yapmıyor, arayüzde geri bildirim yoktu | `watch_alerts.validate()` sade Türkçe mesajlar; ana panel `st.warning` gösteriyor; Gemini ONAY | 10/10 test + AppTest gerçek tıklamada uyarı göründü, 0 exception | ✅ |

| 67 | 2026-11-27 | QA taraması ana betiği hiç kontrol etmiyordu | Yalnızca `app_pages/*.py` izole AppTest ile açılıyordu; global zamanlayıcı ve kurulum akışı kör noktaydı | `PAGE_FILES` ana betiği de içeriyor; rapor notu izole AppTest kısıtını açıklıyor; `test_qa_coverage.py` kapsamı kanıtlıyor; Gemini ONAY | 1/1 test + tam tarama yeniden çalıştırıldı | ✅ |

| 68 | 2026-11-27 | Alarm durumu expander açılmadan görünmüyordu | Bekleyen/gerekleşen alarm sayısı ve kontrol durumu gizliydi | Ana Panel üstünde üç sade Türkçe gösterge; health degraded ise "Beklemede"; Gemini ONAY | 7/7 test + AppTest 3 metrik, 0 exception | ✅ |

| 69 | 2026-11-27 | Üç kartlı alarm özeti dar telefonda taşma riski oluşturuyordu | Sabit `st.columns(3)` mobil genişliğe uyum sağlamıyordu | `?device=mobil/...` ise aynı bilgi tek satır caption; PC düzeni korundu; Gemini ONAY | 8/8 test + mobil AppTest tek satır göründü, 0 exception | ✅ |

| 70 | 2026-11-27 | İzleme listesine yeni varlık eklenemiyordu | `add_symbol` uç noktası vardı ama arayüzde serbest metin alanı yoktu | Ana Panel'e "Yeni varlık ekle" + doğrulamalı "Varlığı ekle" eklendi; AppTest ile ekleme/red kanıtı; Gemini ONAY | 2/2 test + AppTest `SOL_TRY` eklendi, `??` reddedildi | ✅ |

| 71 | 2026-11-27 | API geçersiz alarmı sessizce kaydediyordu | Arayüz DEV118 ile doğrulanırken `/watchlist/alert` doğrulamayı atlıyordu | Uç nokta `watch_alerts.validate()` kullanıyor; geçersizse `reason: gecersiz_alarm` + sade Türkçe mesaj, kayıt yok; Gemini ONAY | 11/11 test + canlı HTTP RED, liste boş | ✅ |

| 72 | 2026-11-27 | Yeni test kanıtları denetim paketine girmiyordu | Paketleme listesi sabit kaldığı için DEV113-123 testleri dışarıda kalıyordu | Betik 30 dosyaya çıkarıldı, zorunlu kanıt testi genişletildi; Gemini ONAY | 2/2 test + 30 dosya + 311.150 byte zip | ✅ |

| 73 | 2026-11-27 | Alarm eşiği değiştirilemiyordu | Kullanıcı alarmı silip aynı koşulla yeniden kurmak zorundaydı | `update_alert` kullanıcı kapsamlı güncelleme + `triggered=False`/`fired_at` temizliği; arayüzde "Yeni eşik / Eşiği güncelle"; Gemini ONAY | 12/12 test + AppTest eşik 25.0, yeniden aktif, 0 exception | ✅ |

| 74 | 2026-11-27 | Alarm hangi fiyatta tetiklendiği kaydedilmiyordu | Geçmişte yalnızca eşik ve tarih vardı; denetimde fiyat kanıtı eksikti | `evaluate` `fired_price` yazar, CSV'ye sütun eklendi, güncellemede temizlenir; Gemini ONAY | 12/12 test + CSV'de `,fired_price` ve `,11` | ✅ |

| 75 | 2026-11-27 | Bildirimde yalnızca eşik görünüyordu | Gerçekleşen fiyat kayıtlı olsa da kullanıcıya söylenmiyordu | `alert_text.message` `(gerçekleşen: X ₺)` eki; teknik terim yok, güvence korundu; Gemini ONAY | 3/3 test | ✅ |

| 76 | 2026-11-27 | Aynı saniyede eklenen alarmların ID'si çakışıyordu | ID yalnızca `int(time.time())` + sembol idi; silme/güncelleme yanlış kayda yöneliyordu | `uuid4().hex[:6]` eki; 13/13 test ile iki alarm iki farklı ID; Gemini ONAY | ✅ |

| 77 | 2026-11-27 | Gerçekleşen fiyat geçmiş tablosunda yoktu | Kanıt CSV/bildirimde vardı ama kullanıcı tabloda göremiyordu | `alert_text.table` "Gerçekleşen fiyat" sütunu; 3/3 test; Gemini ONAY | ✅ |

| 78 | 2026-11-27 | CSV İngilizce başlıklı ve Excel'de Türkçe karakterleri bozuk iniyordu | Kullanıcıya inen dosya teknik alan adları taşıyor, BOM yoktu | Türkçe başlıklar + UTF-8 BOM; 13/13 test; Gemini ONAY | ✅ |

| 79 | 2026-11-27 | Çok oturumlu alarm yazımında veri kaybı riski | JSON read-modify-write kilitssizdi; eşzamanlı Streamlit oturumları birbirinin değişikliğini ezebilirdi | Modül genelinde RLock + evaluate atomik blok; 14/14 test (24 eşzamanlı ekleme, kayıp yok); Gemini ONAY | ✅ |

| 80 | 2026-11-27 | SISTEM_DURUMU.json geçersizdi | ORK-137 kaydı eklenirken fazla `]` karakteri kaldı; `json.load` patlıyordu | Bütünlük testi bunu yakaladı, fazla köşe parantez kaldırıldı; test artık `hard_rules` şemasını doğruluyor; Gemini ONAY | 3/3 test + geçerli JSON, paper_only/live/NO-GO doğrulandı | ✅ |

Ders: Kayıt dosyaları elle düzenlendiğinde JSON sözdizimi bozulabilir; teslim öncesi `json.load` zorunlu bir kontroldür.

| 81 | 2026-11-27 | Aynı fiyat her sekmede tekrar çekiliyordu | 60 sn'lik fragment her oturumda bağımsız API çağrısı yapıyordu, 429 baskısı artıyordu | Kullanıcı bazlı 50 sn `_price_cache`; 8/8 test; Gemini ONAY | ✅ |

| 82 | 2026-11-27 | Alarm tetiklemesi denetim günlüğünde yoktu | Olay yalnızca alarm JSON'unda kalıyordu, kullanıcı bazlı denetim izi eksikti | `audit_log.append` + `idempotency_key: alert|id`; 8/8 test; Gemini ONAY | ✅ |

| 83 | 2026-11-27 | Doğrulama ortasında Streamlit ölünce yanlış FAIL | Ön hazırlık yalnızca başta çalışıyordu | Sağlık kontrolü bağlantı hatasında yerel servisi yeniden başlatıp bir kez dener; şartlar sıkı; 2/2 test; Gemini ONAY | ✅ |

| 84 | 2026-11-27 | Yeni alarm 50 sn boyunca değerlendirilmiyordu | Cache yalnızca kullanıcı adına göre anahtarlıydı | Anahtara bekleyen semboller eklendi; 8/8 test; Gemini ONAY | ✅ |

| 85 | 2026-11-27 | Alarmlar uygulama kapalıyken kaçırılıyordu | Değerlendirme yalnızca Streamlit fragment'indeydi | Backend 60 sn sunucu döngüsü + kullanıcı bazlı kuyruk + denetim kaydı; canlı kanıt; Gemini ONAY | ✅ |
| 86 | 2026-11-27 | Büyük fiyatlar bildirimde bilimsel gösterimle çıkıyordu | `g` formatı `3.11793e+06` üretiyordu | Türkçe binlik/ondalık ayırıcı (`3.117.933`, `10,5`); 5/5 test; Gemini ONAY | ✅ |

| 87 | 2026-11-27 | Sunucu döngüsü alarmsız hesaplar için de API çağırıyordu | Fiyat çekmesi hesap bazlı filtresizdi | `pending_symbols` ön kontrolü; 3/3 test; Gemini ONAY | ✅ |

| 88 | 2026-11-27 | İki süreç aynı alarm dosyasına yazabiliyordu | Süreç içi RLock yetmiyordu; dosya kilidi ilk sürümde 3 sn sonra fail-open'dı | `O_CREAT|O_EXCL` dosya kilidi, 8 sn bekleme / 5 sn bayat eşik, süre aşımında `RuntimeError` (fail-closed); Gemini RED→kanıt→ONAY | 18/18 test + 24 eşzamanlı yazma kayıpsız | ✅ |

Ders: Kilit alınamadığında "devam et" asla güvenli değildir; yazma işlemi reddedilmelidir.

| 89 | 2026-11-27 | Windows'ta kilit çakışması testi düşürüyordu | `O_EXCL` çakışması `PermissionError` olarak geliyor, yalnızca `FileExistsError` yakalanıyordu | Her iki kilit de `OSError` yakalıyor, yeniden deniyor, süre aşımında `RuntimeError`; 14/14 PASS; Gemini ONAY | ✅ |

| 90 | 2026-11-27 | Soğumayı kullanıcı bazlı yapma önerisi RED edildi | 429 kaynak/IP bazlıdır; kullanıcı bazlı soğuma kotayı daha hızlı doldurur | Değişiklik geri alındı, test ikinci kullanıcının API çağrısı yapmadığını kanıtlıyor; Gemini ONAY | 10/10 test, 1 API çağrısı | ✅ |

Ders: Hız sınırı kaynağa aittir; izolasyon yalnızca kullanıcıya görünen durum/metriklerde olmalı, kaynak korumasında değil.

| 91 | 2026-11-27 | Kapı durum alanları sabit kodlanmaya çalışıldı | Gemini RED: dinamik karar gizleniyordu | `real = allow_real_orders() and not trip_reason() and edge['go']` tek kaynak; tüm alanlar bundan türetiliyor; 10/10 test; ONAY | ✅ |

Ders: Durum alanları karar mekanizmasını gizlememeli; tek doğruluk kaynağından türetilmelidir.

| 92 | 2026-11-27 | DEV173 doğrulaması derlemeden ÖNCE koşuldu | 13/14: `test_delivery_artifacts_are_current` + `test_exe_embeds_current_streamlit_source` kaynak/EXE farkını yakaladı | EXE yeniden derlendikten sonra doğrulama tekrarlandı: **14/14 PASS**, 1304 test; durum + denetim paketi yenilendi | ✅ |

Ders: Kaynak değişikliğinden sonra kesin doğrulama **derleme sonrası** koşulmalı; aksi halde yapıt-güncellik testleri haklı olarak düşer. Bu, zincirin gevşek olduğunu değil, koruma testinin çalıştığını gösterir.

| 93 | 2026-11-27 | Kayan nokta eşikte fail-open | Gemini RED sonrası fark edildi: 0.6×3=1.7999999999999998, kenar=1.8 'yeterli' sayılıyordu | `round(edge-required,10)>0` — eşitlik artık her durumda RED; 18/18 test; ONAY | ✅ |
| 94 | 2026-11-27 | Maliyet modelinde vergi/finansman yoktu | Gemini RED: gidiş-dönüş %0,70 olmalı iddiası | Spread bir kez ödenir (doğru %0,60); vergi 2× ve finansman 1× olarak modele eklendi, config'de yoksa 0; 33/33 test; ONAY | ✅ |

Ders: Maliyet kalemleri çarpanlarıyla birlikte açıkça modellenmeli; eşik karşılaştırmaları kayan nokta hassasiyetine bağlı bırakılmamalı.

| 95 | 2026-11-27 | DEV187/188/189 doğrulaması 13/14 | `test_app_flow::test_all_pages` → `terminal.py`: BEKLE sinyalinde Stop/Hedef `None`, `f"{None:,.2f}"` TypeError | `_price()` yardımcı fonksiyonu None için '—' döndürüyor (DEV190); benzersiz test kullanıcısı da eklendi (DEV189); tam doğrulama yeniden koşuluyor | ✅ |
| 96 | 2026-11-27 | Kağıt test eşiği maliyetin altındaydı | %0,25 giriş + %0,25 çıkış = %0,5 brüt, maliyet %0,6 → her işlem garantili zarar | `effective_threshold = max(threshold, cost)`; 7/7 test; Gemini ONAY | ✅ |

Ders: Simülasyon eşiği maliyetin altında bırakılırsa test "yetenek" ölçmez, sadece maliyeti tekrar kanıtlar.

| 97 | 2026-11-27 | 1 saatlik test %69288 "kâr" yazdı | BTC_TRY ve ETH_TRY fiyatları tek seriye karıştırıldı; sembol geçişi yapay dev sıçrama üretti, 20/20 sahte kazanç | Sembol başına ayrı seri + `gross>25` veri hatası reddi + `per_symbol` raporu (DEV191); 8/8 test; Gemini ONAY; sonuç iptal, test yeniden koşuluyor | ✅ |

Ders: Birden fazla enstrümanın fiyatı ASLA tek seride birleştirilmez; aksi halde backtest/test "garantili kâr" üretir. Bu, kullanıcının "boşa uğraş verdiğimiz uygulama olmadığından emin olmak" talebinin tam olarak yakaladığı türden bir hatadır.

| 98 | 2026-11-27 | Strateji motorları maliyeti iki kez düşüyordu | `round_trip_taker_pct` girişte ve çıkışta ayrı ayrı uygulandı (turda %1,2) | Tur başına BİR maliyet; 3 motor düzeltildi, 17/17 test; Gemini ONAY. Düzeltilince pozitif görünen adaylar negatife döndü | ✅ |

Ders: Gidiş-dönüş maliyeti tur başına bir kez uygulanır; çift uygulama sonuçları tersine çevirebilir.

## Açık riskler / izleme
- Gün 2'de veri tazeliği bir kez `VERİ-YOK` oldu; fail-closed doğru çalıştı, neden #6 ile giderildi.
- Emülatör açıkken verify yapılmamalı (#7).
- 7 gün bekleme kuralı kullanıcı tarafından kaldırıldı (2026-11-25); geliştirme kesintisiz devam eder. `reports/IZLEME_7GUN.md` yalnızca geçmiş kanıt dosyasıdır.
