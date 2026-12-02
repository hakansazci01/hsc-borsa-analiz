# DURUM_VE_GOREVLER.md — Merkezi Görev Takibi

> Her işlem öncesi okunur, her değişiklik/tamamlanan görev buraya işlenir.
> Anayasa: `PROJE_ANAYASASI.md` (kanundur). Hata kök nedenleri: `HATA_VE_DENETIM_LOGU.md`.
> **Canlı durum: KAPALI — NO-GO.** `paper_only=True`. Gerçek emir YOK.

## Son güncelleme
2026-11-25 · Kıdemli Full-Stack + Test Mühendisi oturumu

## Kesintisiz gelişim turu (Meta + Gemini ortak onayı, 2026-11-25)
- `::DEV1` outbox + TimescaleDB aynı transaction · `::DEV2` Redis kilit/idempotency concurrency stress
- `::DEV3` kalıcı cihaz kimliği + hedef rozeti + `confirmed{seq,at}` · `::DEV4` Flutter offline kuyruk + `/sync?after_seq` gap-recovery
- `::DEV5` NO-GO negatif güvenlik + 5000 olay catch-up soak · `::DEV6` `/metrics` WS gecikme bütçesi p95<500ms + Flutter gecikme göstergesi
- `::DEV7` backtest skor kartı (HODL benchmark + önceki run) · `::DEV8` empty/loading/error/retry UX durumları
- `::DEV9` bayat komut TTL (120 sn) + replay guard; WS testleri global tracker'dan izole edildi
- `::DEV10` karar denetim izi: her NO-GO için neden + maliyet sonrası NET + replay fingerprint; `/decisions` salt-okunur endpoint + Flutter karar paneli
- `::DEV11` tek sayfa sağlık/komit paneli: paper_only, senkron, bütçe, sıralı NO-GO nedenleri (Gemini), config hash, replay fp; `/health/panel` + Flutter sağlık kartı
- `::DEV12` uçtan uca iki cihaz hata zinciri testi: WS bağlantı → fan-out → replay RED → bayat RED → kopma → `/sync` gap recovery → seq yakınsaması (üretim kodu değişmedi)
- `::DEV13` run geçmişi grafiği: zaman ekseninde maliyet sonrası NET + günlük NO-GO neden kümeleri; `/history` + Windows `st.bar_chart` + Flutter yerel çubuk grafik
- `::DEV14` akıllı parametre öneri motoru: geçmiş NET/eğilim/NO-GO nedenlerinden sezgisel öneri; **ASLA otomatik uygulanmaz** (AST taraması kanıtı); `/suggestions` + Windows/Flutter öneri kartı
- `::DEV15` fiziksel kurulum doğrulama rehberi (`docs/KURULUM_VE_DOGREBILIRLIK.md`) + `tests/smoke_release.py`: paket/endpoint/NO-GO kilidi/adb doğrulaması; gerçek ortam smoke **PASS** (üretim kodu değişmedi)
- `::DEV16` uygulama içi değişim bildirimi: NO-GO nedeni/skor eğilimi değişince Windows `st.warning` + Flutter turuncu kart; `/changes` (push/OS bildirimi YOK)
- `::DEV17` çoklu sembol paper portföy: sembol bazlı maliyet sonrası NET, eşit ağırlıklı portföy NET'i + HODL; `/portfolio` + Windows/Flutter portföy kartı
- `::DEV18` salt-okunur CSV/JSON dışa aktarma: `/export?format=csv|json`, sunucu dosya yazmaz (AST kanıtı), Windows CSV indirme + Flutter kopyala; Flutter kart taşması `Flexible + SingleChildScrollView` ile düzeltildi
- `::DEV19` gerçek BTC_TRY + ETH_TRY verisiyle portföy yenileme: TEK kaynak `tr_candles`, `POST /portfolio/refresh`, istekle çalışır, testlerde fake fetcher (ağ YOK)
- `::DEV20` self-healing hata kurtarma: WS exponential backoff + jitter (30 sn cap, 8 deneme), BAGLI / YENİDEN_DENENİYOR / KOPTU / KAPALI durumları, manuel `retryNow()`; backend `retry()` + `/health/resilient`
- `::DEV21` portföy risk metrikleri: maliyet sonrası NET serisinden max drawdown, volatilite ve en büyük sembol yoğunlaşması; `/risk` + Windows/Flutter risk kartı
- `::DEV22` otomatik haftalık özet: 7 günlük NET, NO-GO neden sayıları, sembol sapması, risk uyarıları; `/weekly` + Windows/Flutter özet kartı (push YOK)
- `::DEV23` parametre sürümleme + roll-back: SHA256 değişmez snapshot, whitelisted parametreler, append-only roll-back, config'e YAZMA YOK; `/params/*` + Windows/Flutter sürüm kartı
- `::DEV24` performans regresyon alarmı: sürüm sonrası NET/drawdown/NO-GO kötüleşince uygulama içi uyarı + roll-back önerisi; **ASLA otomatik uygulanmaz**; `/regressions` + Windows/Flutter alarm kartı
- `::DEV25` kapsamlı performans profili: render/verify bütçeleri + WS p95 tek panel; `/perf` + Windows/Flutter performans kartı
- `::DEV26` ikinci fiyat kaynağı çapraz doğrulama: birincil borsapy + ikincil binance.tr ticker (salt OKUMA), sapma OK/UYARI/SAPMA; `/price/check` + Windows/Flutter durum göstergesi
- `::DEV27` veri tazeliği alarmı: 300 sn TTL aşımı / doğrulama yoksa tüm kanıtlar BAYAT; `/freshness` + Windows kırmızı banner + Flutter bayat kartı
- `::DEV28` strateji karar defteri: her kararın gerekçesi + NET/HODL + risk/regresyon + tazelik kanıtı tek sayfada; `/journal` + Windows/Flutter defter kartı
- `::DEV29` salt okunur denetim raporu: karar defteri + kanıtlar → taşınabilir HTML (tarayıcıdan PDF), sha256 kanıtı; `/report` + Windows indirme + Flutter rapor kartı
- `::DEV30` çoklu zaman aralığı analizi: 5m/15m/1h/4h için aynı maliyet sonrası NET/skor kartı; `/timeframes` + Windows/Flutter karşılaştırma kartı
- `::DEV31` öneri motoru v2: çoklu aralık + risk + regresyon kanıtları TEK öneride, **ASLA otomatik uygulanmaz**; `/suggestions/v2` + Windows/Flutter birleşik öneri kartı
- `::DEV32` doğrulama hızlandırma: `pytest-xdist -n 4` (kapsam korunur, xdist yoksa seri fallback); verify **283.52 sn → 118.85 sn**
- `::DEV33` mobil kullanım: uygulama içi **PC IP:port ayarı** (kalıcı, test + reconnect + normalize), ilk açılış NO-GO yardımı, `KULLANIM_KILAVUZU.md` pakette — kullanıcının girdiği TEK veri PC IP'sidir, emir YOK
- `::DEV34` ilk açılış sihirbazı: 3 adım (NO-GO güvenlik → PC IP → bağlantı testi), bir kez gösterilir, ayardan yeniden açılır
- `::DEV35` telefon kurulum kodu: Windows KÂR MERKEZİ'nde `HSC1-...` kodu, Flutter sihirbazda "yapıştır" — **kamera izni YOK**, bozuk kod fail-closed
- `::DEV36` NO-GO + son NET özet rozeti: mobil ana ekranda tek bakışta durum; kopuk/bayat/veri-yoksa N/A (fail-closed)
- `::DEV37` uygulama içi yardım: ? simgesi → NO-GO kuralları, PC IP girişi, panel anlamları, sorun giderme, gizlilik (7 bölüm, Türkçe)
- `::DEV38` mobil hızlı eylemler: ⚡ → durum sorgula / sayfa odağı / izlemeyi duraklat; emir çağrısı yok, kopuksa kuyruğa yazılır
- `::DEV39` denetim raporu kopyalama: Flutter 📋 düğmesiyle düz metin NO-GO özeti panoya (native paylaşım YOK)
- `::DEV40` defter arşivleme: mevcut rotasyona SHA256 manifest + yeni defterler; kanıt zinciri doğrulanır, kurcalama fail-closed
- `::DEV41` tek sayfa sistem özeti: `/overview` sağlık+risk+son karar+regresyon+tazelik; Flutter üstte özet kartı
- `::DEV42` günün özeti: `/digest` son 24 saat NET + NO-GO sayısı + en sık neden; uygulama içi kart, e-posta/push YOK
- `::DEV43` GO açık hesap: `/go-gap` 7 eşiğin ne kadar eksik olduğu (DSR/PBO/OOS/işlem/drawdown/tazelik/regresyon); rapor GO VERMEZ, karar kullanıcıda
- `::DEV44` kağıt üstü deney planı: `/experiment-plan` 7 eşik × backtest/walk-forward/veri aralığı/deneme sayısı + kanıt şablonu; **otomatik çalıştırma YOK**, GO kararı kullanıcıda
- `::DEV45` deney kayıt defteri: `/experiment-log` kanıt şablonu formu (Windows + Flutter), fail-closed doğrulama, append-only + dedupe; **backtest çalıştırılmaz**, secret alanlar atılır
- `::DEV47` güvenli kurulum köprüsü: ana ekranda "kendini hazırla" teması + **Yükle** butonu; tek kullanımlık HMAC+TTL token, LAN APK + SHA256, `sms:` URI ile SMS uygulamasına devir (API anahtarı YOK), Windows↔mobil izinli komut; **son onay kullanıcıda**, otomatik GO/emir YOK
- `::DEV48` kanıt ↔ GO entegrasyonu (ertelenen `::DEV46` tamamlandı): kanıt girilen eşik "kanıt girildi / doğrulanmadı" işaretlenir, `go=False` ve eşik başarısı değişmez; mobil/Windows kartında kanıt sayısı görünür
- `::DEV49` kurulum köprüsü durum takibi: `/install/status` tek kullanımlık token durumları (geçerli / kullanıldı / süresi doldu) Windows tablo + mobil kartta; otomatik GO YOK
- `::DEV50` gerçek QR görseli: Windows KÂR MERKEZİ'nde kurulum linki ve `HSC1-...` kodu için QR PNG (`segno`); telefonda kamera izni YOK, metin yapıştırma devam, salt çizim
- `::DEV51` kanıt formu akıllı doldurma: `/evidence/suggest` eşik seçilince ilgili alanları önerir (Windows + Flutter); kullanıcı onayı şart, kayıt yazmaz, otomatik çalıştırma/GO YOK
- `::DEV52` ilk deneme yapılandırması: `/experiment-config` en yakın eşik için backtest/walk-forward ayarları + boş kanıt iskeleti dosyası; `executable=False`, çalıştırma YOK, GO YOK
- `::DEV53` arayüz temizliği: teknik dosya yolları (`ui/fee_model.py` vb.) Türkçe etiketlere çevrildi; teknik kanıt yalnızca denetim loglarında, 7 sayfada 0 sızıntı
- `::DEV54` denetim kanıtları: `/report/modules` + `/report/text` DEV44-53 özetleri tek sayfada; salt okunur, `go=False`
- `::DEV55` mobil erişilebilirlik: Semantics etiketleri, yazı boyutu tercihi (küçük/normal/büyük, anında uygulanır), büyük yazıda taşma testi
- `::DEV56` tema tercihi: açık/koyu/otomatik kalıcı (Windows + Flutter); koyu temada NO-GO kilit rozeti yüksek kontrast, karar/kilit değişmez
- `::DEV57` performans bütçesi paneli: `/performance/panel` son 5 verify süresi + test sayısı + EXE/APK boyutu + replay parmak izi; Windows + mobil, salt okunur
- `::DEV58` denetim raporu güçlendirmesi: panoya kopyalanan düz metine DEV54 modül kanıtları + DEV57 bütçe özeti eklendi; native share YOK
- `::DEV59` hızlı eylem erişilebilirliği: ⚡ FAB + eylem listesi + komut sonucu Semantics etiketleri/canlı duyuru; izinli komutlar ve emir yasağı değişmedi
- `::DEV60` sabit güvenlik banner'ı: ana ekran + kurulum/kanıt dialoglarında PAPER-ONLY / GERÇEK EMİR YOK / NO-GO, ekran okuyucu etiketli
- `::DEV61` kanıt zinciri doğrulama: `/evidence-chain` arşiv SHA256 + replay fp + kanıt defteri + APK manifesti tek komutla; sonuç rapora yazılır, çalıştırma/GO YOK
- `::DEV62` kanıt arşivi: `/evidence-archive` tüm denetim raporları tek zip + SHA256 manifest (dosya hash zinciri); taşınabilir, salt okunur, GO YOK
- `::DEV63` tam QA taraması: tüm Windows sayfaları + endpoint'ler + Flutter; laboratuvar ağır analizi düğmeye alındı, 3 sayfadaki teknik yol sızıntısı etiketlendi, QA aracının kendi hataları düzeltildi (#18)
- `::DEV64` Windows güvenlik şeridi: 28/28 sayfada PAPER-ONLY / GERÇEK EMİR YOK / NO-GO (tek bileşen, tema uyumlu); karar ve emir kuralları değişmedi
- `::DEV65` mobil kopma rehberi: bağlantı kopunca Türkçe 5 adım + tek dokunuşla yeniden bağlan; kuyruk korunur, emir YOK, NO-GO korunur
- `::DEV66` mobil yardım kısayolları: tema / yazı boyutu-erişilebilirlik / güvenlik, tek dokunuşla ayar dialogu; mevcut altyapı kullanıldı, emir kuralları değişmedi
- `::DEV67` 48dp dokunma hedefi: tüm kritik butonlar asgari 48×48 + Semantics, yardımda erişilebilirlik raporu, büyük yazıda taşma testi
- `::DEV68` canlı aktivite rozeti: AppBar'da BAĞLI/KOPTU + son senkron + EMİR YOK · NO-GO tek rozette, mevcut client state'i kullanılır
- `::DEV69` güvenlik sözleşmesi: tüm GET endpoint'lerinde GO/live/armed/auto_run True olamaz, verdict NO-GO, secret sızmaz; otomatik regresiyon (test-only)
- `::DEV70` mobil NO-GO rozeti: aktivite/kilit rozetleri dokunulur → güvenlik bilgisi; 48dp + Semantics, emir kuralları değişmedi
- `::DEV71` çapraz platform uyumu: Flutter endpoint'leri ↔ backend sözleşmesi + NO-GO/paper_only mesajı iki platformda aynı; otomatik regresiyon (test-only)
- `::DEV72` ANA GİRİŞ mobil kurulumu: `streamlit_app.py` giriş-öncesi ve giriş-sonrası panel — yön seçimi, telefon numarası, link + SMS + QR + token durumu; PAPER-ONLY şeridi (#22)
- `::DEV73` bot denetimi: 433 dosya AST tarandı, 6 emir yolu 6/6 merkezi kapıda, 0 sızıntı; dünya borsaları öncesi kilit kanıtlandı (#23)
- `::DEV74` dünya borsaları: 30 borsa, bölge→borsa→sembol iç içe; yfinance ile API anahtarı YOK; Windows sayfası + Flutter kartı; salt okunur, emir YOK, NO-GO
- `::DEV75` Telefona kurulum sihirbazı: ham URL/yüzde kodlaması yerine okunabilir Türkçe SMS metni, 4 numaralı adım, kopyalanabilir bağlantı, SMS uygulamasına devir, QR, durum rozeti, yeni kod (#25)
- `::DEV76` Gerçek "Bağlantıyı kopyala" düğmesi (`ui/clipboard.py`: Windows `clip.exe` + Tk fallback, fail-closed); kopyalama başarı/başarısız caption'ı AppTest ile kanıtlandı (#26)
- `::DEV77` Android paritesi: `install_wizard.dart` Windows ile birebir aynı 4 adım + okunabilir SMS metni; ana kurulum diyaloğuna bağlandı, 69/69 Flutter testi
- `::DEV79` Meta + Gemini ortak onayıyla GO/live/armed sözleşme regresyonu (49 GET + 9 POST, 4/4) ve kapsamlı hata taraması: #28 `eval` kaldırıldı, #29 bildirim neden kodu; #30 WebSocket global kuyruk izolasyonu; 29 sayfa/49 endpoint temiz
- `::DEV80` HER İŞLEM geri bildirimi: ne yaptım / nasıl / beklenen / sonuç / sıradaki adım; 9 ortak eylem Windows + Android'de aynı; `/action/feedback`
- `::DEV81` Anlık veri: zaman dilimi bazlı tazelik + üstel geri çekilme (30 sn üst sınır), bayat veri GO vermez; `/data/freshness/policy`, `/data/freshness/check`
- `::DEV82` Dünya borsaları: 30 borsa / 90 sembol sonek doğrulaması, 0 yinelenen; güvenli ağ okuması; `/global/validate`; iki platformda görünür
- `::DEV83` Kullanıcı talebi: PAPER-ONLY şeridi YALNIZCA ana sayfada (aynı görünüm), 29 alt sayfadan kaldırıldı (#31); parite/QA testleri güncellendi
- `::DEV84` F5/yenilemede oturum korunur: `ui/session_persistence.py`, 7 gün TTL, şifre saklanmaz; kullanıcı bulunduğu sayfada kalır (#33)
- `::DEV85` Gerçek kök neden düzeltildi: ana betik tüm sayfalarda çalışıyordu; `st.context.url` kapısıyla şerit + başlık + kurulum paneli yalnızca ana sayfada (#32)
- `::DEV86` Meta+Gemini çift onay protokolü: emir kapısı derin denetimi — en alt ağ kapısına kill-switch/HALT tek otoritesi (#34); `/gate/status`; Gemini RED→ONAY (I/O kanıtı sonrası)
- `::DEV87` Bot sağlamlığı: risk frenleri istisnada fail-closed (#35), zamanlayıcı başarı sonrası işaretleme + retry (#36), SMS süresi gerçek TTL (#37); kullanıcı telefonuna 60 dk kurulum köprüsü kuruldu
- `::DEV88` YÖNETİM paneli: `hakansazci` yönetici; kullanıcılar, eylem izi, oturum/cüihaz özeti ve yetki matrisi salt okunur görünür; şifre/anahtar YOK, gerçek emir YOK
- `::DEV89` Gemini onaylı iki adım: kilit alarm/log kuralları (5 dk cooldown, `/gate/alerts`) + dağıtım öncesi kontrol listesi (7/7, `/deploy/checklist`); yönetici panelinde görünür
- `::DEV90` Telefon indirme akışı düzeltildi (#38): GET önizleme kodu tüketmez, POST form → dosya anahtarı, Range/206 + attachment; Windows ve Android metinleri güncellendi
- `::DEV91` Android 3/3 bağlantı testindeki kilitli düğme düzeltildi (#39): tüm ağ adımları timeout'lu, üst sınır 12 sn, fail-closed; yeni APK
- `::DEV92` HAZIR APK (#40): PC adresi `192.168.1.122:8010` derlemeye gömüldü, ilk açılış sihirbazı atlanır; indirip açınca doğrudan bağlanır, 77/77 Flutter
- `::DEV93/94` ANDROID↔WINDOWS BİREBİR (#41): Android artık PC Streamlit arayüzünün tamamını WebView'de gösterir; kullanıcı adı/şifre ile giriş, imzalı 8 saatlik oturum (URL'de değil çerezde), PC'den mobil sayfa odağı; Gemini RED→ONAY, 80/80 Flutter
- `::DEV95` Mobil düzen (#42): yan çubuk yerine ☰ menü, tek sütun akış, 44dp dokunma alanları, mobil mod çerezle korunur; 7/7 + 80/80
- `::DEV96` Kullanıcı gibi canlı test: PC 29/29 + mobil 8/8 sayfa 0 hata; disclosure onayı, çalışan menü ve çıkışta token iptali düzeltildi (#43/#44/#45)
- PC↔mobil iletişim canlı doğrulandı: çift yönlü durum komutu, sayfa yönlendirme ve odaklama; heartbeat iki cihaz çevrimiçi, sıralı kuyruk 0 bekleyen, yanıt kayıtları mevcut
- `::DEV97` Mobil alt gezinme çubuğu (5 kısayol, 48dp), `st.page_link` Page-nesnesi düzeltmesi (#47), Gemini ONAY
- `::DEV98` İzleme listesi + fiyat alarmı: kullanıcıya özel, PC/mobil senkron, token korumalı endpoint'ler, tek sefer tetikleme (#46), Gemini ONAY
- `::DEV99` Karar eğitim kartları: NET/NO-GO/DSR/PBO/HODL/Drawdown/Edge/tazelik sade Türkçe, 3 sayfada ve Android'de görünür (#48), Gemini ONAY
- `::DEV100` Mobil erişilebilirlik: A-/A+ yazı ölçeği (4 kademe) + yüksek kontrast, oturumda kalıcı; canlı DOM doğrulandı (#49), Gemini ONAY
- Canlı görsel/Lighthouse denetimi: mobil ekran taşmasız, erişilebilirlik **1.00**, en iyi uygulamalar **1.00** (#50 kontrast + başlık sırası düzeltildi)
- `::DEV102` İzleme listesi/alarm yönetimi: sembol/alarm silme, tetiklenenleri temizleme, token korumalı uç noktalar, IDOR çapraz kullanıcı testi (#51), Gemini RED→kanıt→ONAY
- `::DEV103` Çapraz cihaz alarm bildirimi: `alert_notify` salt bildirim komutu (emir değil), karşı cihazda toast (#52), Gemini ONAY
- `::DEV104` Alarm geçmişi + CSV dışa aktarma: kullanıcıya özel, iki cihazda aynı kayıt (#53), Gemini ONAY
- `::DEV105` Alarm değerlendirmesi genel 60 sn zamanlayıcıya taşındı; Ana Panel yalnızca son sonucu gösterir (#54), Gemini ONAY
- `::DEV106` Çok sembollü alarm fiyatı: WS fiyatının sembol taşımaması kaynaklı yanlış atama kalktı; bekleyen tüm semboller sembol başına `ticker_price` ile değerlendirilir; 9 sn zaman bütçesi, 6 sembol sınırı, 5 dk 429 cooldown, fail-closed (#55), Gemini ONAY
- `::DEV107` Kritik kuyruk düzeltmesi: `alert_notify` artık `mirror_sequence` ve `session_mirror` whitelist'lerinde de izinli — bildirim gerçekten karşı cihaza kuyruklanıyor; 10 dk TTL ile bayat bildirim gösterilmiyor (#56), Gemini ONAY
- `::DEV108` Bildirim teslimi sayfaya bağlılıktan kurtarıldı: genel 60s fragment her sayfada `ack + apply_notify` çalıştırıyor, sıra korunuyor; `st.toast()` None dönüşü kaynaklı etki hatası açık onayla düzeltildi (#57), Gemini ONAY
- `::DEV109` Alarm fiyatı sembol türüne göre seçiliyor: kripto → Binance TR, hisse → ücretsiz yfinance + `.IS` yedeği; zorunlu `cfg` argümanı eksikliği canlıda yakalanıp düzeltildi (#58), Gemini ONAY
- `::DEV110` Ayna kuyruğu kullanıcı bazlı: komutlara `user` alanı, tüm okuma/yazma fonksiyonlarında filtre, eski kayıtlar uyumlu; çapraz hesap sızıntısı canlıda RED (#59), Gemini ONAY
- `::DEV111` Alarm sağlık durumu: fiyat kaynağı yanıt vermediğinde sade Türkçe açıklama, teknik sayaçlar denetimde (#60), Gemini ONAY
- `::DEV112` Alarm metinleri sade Türkçe: `ui/alert_text.py` tek kaynak, bildirim ve tablolar kullanıcıya anlaşılır, teknik anahtarlar yalnızca denetimde (#61), Gemini ONAY
- `::DEV113` Denetim paketi tek kaynak betikle hazırlanıyor: DEV102-112 kaynak/test kanıtları eklendi, zip içeriği test ediliyor (#62), Gemini ONAY
- `::DEV115` Doğrulama ön hazırlığı: kapalı yerel servisler (8010/8501) otomatik başlatılıyor, sağlık kontrolü sıkı kalıyor (#63), Gemini ONAY
- `::DEV114` Tam QA yeniden tarandı: 30 sayfa / 0 hata, 60 endpoint / 0 hata (DEV102-113 sonrası)
- `::DEV116` EXE gömülü kaynak kanıtı: CArchiveReader ile bayt bayt eşitlik + özellik belirteçleri (#64), Gemini ONAY
- `::DEV117` Her alt sayfada paper-only/NO-GO güvence satırı (#65), Gemini ONAY
- `::DEV118` Alarm giriş doğrulaması: geçersiz eşikte sade Türkçe uyarı (#66), Gemini ONAY
- `::DEV119` QA taraması ana betiği de kapsıyor: global zamanlayıcı/kurulum kör noktası kapandı (#67), Gemini ONAY
- `::DEV120` Ana Panel alarm özeti: bekleyen/gerekleşen/kontrol durumu tek bakışta (#68), Gemini ONAY
- `::DEV121` Alarm özeti mobil responsif: telefonda tek satır, PC'de üç kart (#69), Gemini ONAY
- `::DEV122` İzleme listesine yeni varlık ekleme arayüzü + doğrulama (#70), Gemini ONAY
- `::DEV123` `/watchlist/alert` API'si arayüzle aynı doğrulamayı uyguluyor (#71), Gemini ONAY
- `::DEV124` Denetim paketi 30 kanıt dosyasına çıkarıldı (yeni testler + QA betiği) (#72), Gemini ONAY
- `::DEV125` Alarm eşiği güncellenebiliyor + yeniden silahlandırma, IDOR korumalı (#73), Gemini ONAY
- `::DEV126` Tetikleyen gerçek fiyat (`fired_price`) kayıt/CSV'de (#74), Gemini ONAY
- `::DEV127` Bildirim metninde gerçekleşen fiyat sade Türkçe gösteriliyor (#75), Gemini ONAY
- `::DEV128` Alarm ID'leri benzersiz (uuid4 eki) (#76), Gemini ONAY
- `::DEV129` Geçmiş tablosunda "Gerçekleşen fiyat" sütunu (#77), Gemini ONAY
- `::DEV130/131` CSV Türkçe başlıklar + UTF-8 BOM (Excel uyumu) (#78), Gemini ONAY
- `::DEV132` Alarm JSON yazımları RLock ile atomik, çok oturumlu kayıp yok (#79), Gemini ONAY
- `::DEV133` Teslim öncesi bütünlük testi: bozulan SISTEM_DURUMU.json yakalandı ve düzeltildi (#80), Gemini ONAY
- `::DEV135` Kullanıcı bazlı 50 sn fiyat önbelleği, mükerrer API baskısı azaldı (#81), Gemini ONAY
- `::DEV136` Alarm tetiklemesi kullanıcı denetim günlüğüne idempotent kayıt (#82), Gemini ONAY
- `::DEV137` Durum kaydı gerçek yapıtlarla senkronize (`sync_durum.py`)
- `::DEV138` Sağlık kontrolü tek seferlik yeniden deneme (#83), Gemini ONAY
- `::DEV139` Fiyat önbelleği anahtarı sembol kümesini içeriyor, yeni alarm anında geçerli (#84), Gemini ONAY
- `::DEV140` Durum senkronizasyon betiği denetim paketinde kanıt olarak yer alıyor
- `::DEV141/142` Alarmlar sunucuda 60 sn'de bir değerlendiriliyor (uygulama kapalıyken de), Türkçe sayı biçimlendirme (#85/#86), Gemini ONAY
- `::DEV143` Sunucu döngüsü alarmsız hesapları atlıyor, gereksiz API yükü yok (#87), Gemini ONAY
- `::DEV144` Alarm JSON'u süreçler arası dosya kilidi + fail-closed (#88), Gemini RED→ONAY
- `::DEV145` Durum kaydı gerçek doğrulama raporundan otomatik güncelleniyor
- `::DEV147` QA taramasında sunucu alarm döngüsü kapatılıyor (yan etki yalıtımı)
- `::DEV148` Kök neden günlüğü numaraları kalıcı testle doğrulanıyor (88/88 eksiksiz)
- `::DEV149` Android WebView/APK parity kanıtı kalıcı testte
- `::DEV150` Backend açılışta alarm kontrolü hemen yapıyor, sonra 60 sn döngü
- `::DEV151` Tüm kök neden kayıtları çözüm işaretiyle doğrulanıyor
- `::DEV152` Sunucu alarm döngüsü hataları gözlemlenebilir sayaçta
- `::DEV153` `GET /alerts/scheduler-status` salt okunur denetim uç noktası
- `::DEV154` 31 sayfa / 61 endpoint tam QA temiz
- `::DEV156` Denetim günlüğü süreçler arası kilitli + idempotent
- `::DEV157` Hisse alarmı bildiriminde günlük kapanış şeffaflığı
- `::DEV158` Alarm sağlık mesajında son kontrol saati
- `::DEV159` Gizli anahtar kalıbı taraması kalıcı testte (0 bulgu)
- `::DEV160` Yinelenen alarm eklemesi sade Türkçe uyarıyla engelleniyor
- `::DEV161` Windows kilit çakışması (`PermissionError`) fail-closed ele alındı (#89)
- `::DEV162` Karar eğitim kartlarına "Fiyat alarmı ≠ emir" açıklaması eklendi
- `::DEV163` Durum kaydı QA metriklerini gerçek rapordan okuyor
- `::DEV164` Alarm sağlık sayaçları kullanıcı bazlı, çapraz etki yok
- `::DEV165` 429 soğuması kaynak bazlı global kaldı (Gemini RED → doğru tasarım → ONAY, #90)
- `::DEV167` Paper sonuçların gerçek performansı garanti etmediği açıkça bildiriliyor (araştırma)
- `::DEV168` Dağıtım kontrol listesi bu şeffaflık uyarısını kanıt olarak doğruluyor
- `::DEV169` Denetim paketi 41 kanıt dosyasına çıkarıldı
- `::DEV170` Kapı durum alanları tek doğruluk kaynağından dinamik türetiliyor (Gemini RED→ONAY, #91)
- `::DEV171` QA raporu replay parmak izini içeriyor (kanıtın kod sürümü)
- `::DEV172` Replay kanıtı alarm karar yolunu da kapsıyor (fp `6d6564aad0e5`)
- `::DEV173` Alarm bildirimi bileşik idempotency anahtarı (kuyruk + denetim aynı anahtar, fp `10fd387ee1b5`)
- `::DEV174` Bayat bildirimler tek geçişte temizleniyor, taze bildirim gecikmiyor (fp `825f817dd040`)
- `::DEV175` TTL dolan bildirim dedupe anahtarı serbest bırakılıyor (geç retry teslim edilir, fp `cb7f1ea746fe`)
- `::DEV176` Dağıtım listesi QA kanıtının kod sürümüyle eşleşmesini zorunlu kılıyor
- `::DEV177` Ardışık taze bildirimler tek döngüde teslim ediliyor (sıra korunur, fp `90e4998219db`)
- `::DEV178` Yerel alarm tetikleme/teslim hataları gözlemlenebilir (sessiz hata yok, fp `b3392ef74d1e`)
- `::DEV179` Edge kanıtı zaman damgası TZ-uyumlu ve gelecek tarihe kapalı (fp `dc7463ef9334`)
- `::DEV180` Edge verdict iç tutarlılığı zorunlu: go bayrağı tek başına kapı açmıyor (fp `0a94eb0be6c9`)
- `::DEV181` Denetim paketinde SHA256 manifest — kanıtların değişmediği doğrulanıyor
- `::DEV182` Net kâr odağı: maliyet sonrası beklenti → işlem sayısı/risk planı + sade Türkçe analiz raporu
- `::DEV183` Maliyet dökümü şeffaf (vergi/finansman dahil), tam eşikte fail-open düzeltildi (Gemini RED→ONAY, #93/94)
- `::DEV184` Gerçek fiyat verisiyle 1 saatlik kağıt emir testi hazır — gerçek para yolu KAPALI (kullanıcı talebiyle güvenli sürüm)
- `::DEV185` Test çalıştırıcısı kanıt defteri + sade Türkçe rapor yazıyor (emir YOK)
- `::DEV186` Gerçek mod hazırlık analizi: 6 koşuldan 5'i tamam, net kanıt eksik — mod açılmadı
- `::DEV187` 1 saatlik test artık gerçek salt-okunur ticker'dan örnek alıyor (alarm listesine bağlı değil)
- `::DEV188` Kağıt test eşiği maliyetin altına düşmüyor
- `::DEV189` xdist test yarışı kök nedeni çözüldü (süreç bazlı benzersiz test hesabı)
- `::DEV190` Terminal sayfası BEKLE sinyalinde çöküyordu — None değerler güvenli gösteriliyor
- `::DEV191` Kağıt testte semboller karışıyordu (sahte %69288) — sembol bazlı düzeltildi, ilk sonuç iptal
- `::DEV192` 1 saatlik test: 240 örnek, 0 işlem, net %0 — "fırsat yok" kanıtı ve analiz raporu eklendi
- `::DEV193/194` Gerçek geçmiş veriyle kanıt biriktirme: 111 işlem, net %0,174 — kenar yok, gerçek emir kapalı
- `::DEV195` Son derin analiz: hazır değil / NO-GO (DSR 0, PBO 0.333)
- `::DEV196/197` Maliyet farkındalıklı strateji: gerçek veride trend/meanrev NET negatif — GO yok
- `::DEV198/199` Rejim filtresi + maker adayı: kısa pencere yanılsaması DSR/PBO ile yakalandı — GO yok
- `::DEV200/201` BNB gerçek veri adaptörü + test: taker/maker NET negatif, TL nakit sinyalsiz — GO yok
- `::DEV202` Tam denetim raporu: teknik hazırlık tam, net kâr kanıtı yok — gerçek emir kapalı
- `::DEV203/204` En geniş veriyle 120 aday tarandı: 0'ı geçti, en iyi net -%4.75 — kullanıcı onayı bekleniyor
- `::DEV205` Sayfalı public veri (4000 bar) eklendi; 240 adayın 2'si pozitif net ama DSR/PBO yetersiz — gerçek emir kapalı
- `::DEV206/207/208` ATR izleyen stop + purged holdout doğrulaması: eğitim kârları holdout'ta eridi, hiçbir aday geçmedi
- `::DEV209` 30 dk son analiz: 120 örnek / 0 işlem; Gemini ile ortak NO-GO kararı, gerçek emir açılmadı
- `::DEV210` Hesap bazlı kâr politikası: 876.77₺ için HOLD (kanıt yetersiz), gerçek emir kapalı
- `::DEV211/212` Başarı olasılığı analizi + çift maliyet hatası düzeltildi — işlem açılsaydı tutarlı başarı yok (NO-GO)
- `::DEV213` Tam sistem/Android uyum denetimi: 14/14 + 80/80 + parite 3/3, Gemini genel sürüm ONAY (gerçek emir kapalı)
- `::DEV214` Maliyet farkındalıklı tahmin filtresi: zayıf sinyaller maliyeti aşamıyor, işlem yok — gerçek emir kapalı
- `::DEV215` "Kâr gelince sat" kuralı gerçek veride zararlı; stop/maliyet şart — NO-GO korundu
- `::DEV216` Kullanıcının "kâr sonrası ilk düşüşte sat" önerisi test edildi; gürültü+maliyet zararı artırıyor
- `::DEV217` 8 saatlik gece gözlemi: 960 örnek / 0 işlem / net %0, maliyet fırsatı oluşmadı — NO-GO
- `::DEV218` Gerçek komisyon %0.10 ile maliyet kalibre edildi; fırsatlar arttı ama kanıt eşiği altında — NO-GO
- `::DEV219` Olasılık sıralamalı parçalı rotasyon kuruldu (5/5 test); gerçek veride 95 işlem ama net negatif, DSR <0.24, PBO 0.50 — NO-GO; Gemini yanıt alınamadı
- `::DEV220` "Yükselişte elleme, düşüş öngörüsünde sat" kuruldu (5/5 test); 5 coin/413 işlem ama net -339%/-298%/-174%, DSR ~0, PBO 0.17-0.29 — NO-GO; Gemini yanıt alınamadı
- `::DEV221` Olasılık özelliği arayüze bağlandı ("Olasılık Portföyü" sayfası + risk ayarı); bağımsız misafir akışı test edildi, 9/9 test + QA temiz; Atak riskiyle net -%383.83, DSR 0.0, PBO 0.357 — NO-GO
- `::DEV222` keepalive artık Streamlit sağlığını da izliyor; düşen arayüz 8 sn'de otomatik ayağa kalktı (200 ok). launcher+worker çifti NORMAL, global süreç temizliği yanlış olduğu için geri alındı — NO-GO korundu
- Kırılgan test: `float(now*1000)` milisaniye ileri sapması `age>=0` fail-closed kontrolünü düşürüyordu; tamsayı ms + 1 ms çek ile düzeltildi, güvenlik kuralı değişmedi
- `::DEV223` Canlı KAĞIT olasılık motoru kuruldu ve aktifleştirildi (Yükselişte tut + Atak); gerçek fiyatlarda 5 parçalı AL açıldı, zincir-hash'li defter, arka plan worker ayakta — gerçek emir kapalı, NO-GO
- `::DEV224` Motora kalp atışı tur kaydı ve 2 saatlik maksimum bekleme süresi eklendi; işlem olmasa da tur görülebiliyor, pozisyon sonsuza dek açık kalmıyor — NO-GO korundu
- Canlı kağıt motor ilk 5 işlemi kapattı: brüt +%0.88, maliyet sonrası net -%2.12 (5×%0.6); 5 işlemin 1'i kârlı — gerçek emir kanıtı oluşmadı, NO-GO
- `::DEV225` Altın/gümüş (Yahoo GC=F/SI=F) kağıt çalışması: 502 bar, 62-78 işlem, net -%99…-133, DSR <0.36 — NO-GO
- `::DEV226` BIST gün içi maliyet modeli: gidiş-dönüş %0.2108, %0.3 hedefte başa baş %85.1; 3/3 test — NO-GO; Gemini yanıt alınamadı
- `::DEV227` Gün içi mean-reversion modülü (5dk BIST): THYAO -%8.4 / GARAN -%19.1 / ASELS -%34.7, DSR ~0, PBO 0.17-0.5; 4/4 test — NO-GO
- `::DEV228` Birleşik kâr odaklı katman + hayatta kalma yanlılığı düzeltmesi; 4 varlık × 3 çıkış modu net negatif; Binance TR kanıt şartlı kademeli yol planı yazıldı — NO-GO, Gemini yanıt alınamadı
- `::DEV229` Gerçek emir defteri maker/spread simülasyonu: 8 turda makas %0.0017 < %0.30 taban, kotasyon/Emir yok; Hummingbot/Avellaneda yöntemi kağıda bağlandı — NO-GO
- `reports/SON_SENARYO.md` 17:00/18:00 brifingi: sistem durumu, 9 yaklaşımın sonucu, Binance TR kanıt şartlı kademeli yol ve doğrulama özeti hazırlandı
- `::DEV230` "SİSTEM DURUMU" sayfası: çalışıyor mu kanıtı, test edilen/edilmeyenler, her menünün sade açıklaması, son kurgusal işlemler — QA 33 sayfa temiz
- `::DEV231` BOT DURUMU ışığı "BOT ÇALIŞIYOR" olarak düzeltildi (eskiden gerçek emir kapalı olduğu için "BOT KAPALI" yanıltıcıydı); teknik config satırı gizlendi, "Kağıt modda botu başlat" düğmesi eklendi ve gerçek kullanıcıyla test edildi — kapı NO-GO korundu
- `::DEV232` "Kullanıcı Kararı" sayfası: analizlere rağmen gerçek para isteyen kullanıcı için 4 risk onayı + "KENDİ KARARIM" ifadesiyle kayıtlı karar akışı; kapıyı açmaz, emir göndermez — NO-GO korundu
- `::DEV233` KULLANICI ONAYLI TEK EMIR yolu: kullanıcı 4 onay kutusuyla onaylayıp ayrı düğmeyle emri gönderir; sınırlar kullanıcı tarafından ayarlanabilir (varsayılan ₺1000/gün 10 emir), 15 dk tek kullanımlık, kill-switch üstün — varsayılan PAPER-ONLY/NO-GO korundu, 7/7 test
- Kullanıcı geri bildirimi: "çok katı kurallara gerek yok, sadece uyar, kararı bana bırak" — yazı ifadesi kaldırıldı, limitler kullanıcıya devredildi, uyarılar bilgilendirme olarak kaldı
- `::DEV234` Akıllı Yaptırım: sembol bazlı net beklenti + %95 güven aralığı + drawdown + kazanma oranı; kademeli UYARI/KÜÇÜLT/SOĞUT/DURDUR, eşikler kullanıcıda, kağıt motora bağlı. Gerçek defterde 5 coinin 4'ü KÜÇÜLT, 1'i UYARI — NO-GO korundu
- `::DEV235` Kullanıcı Kararı sayfasına "Varlık Erişimi" tablosu: kripto gerçek emir açık (Binance TR anahtarı var), BIST hissesi kapalı (broker anahtarı yok), altın/gümüş ve dünya hisseleri salt okunur — kullanıcıya net bilgi
- `::DEV236` Kullanıcı koşullu kural motoru + "Kurallarım" sayfası: fiyat/olasılık/öngörü koşulları, AL/SAT/BEKLE/HATIRLAT, limit sapması, tek seferlik, bildirim; kağıt motor her turda değerlendirir, otomatik gerçek emir yok — 5/5 test, QA 36 sayfa temiz
- `docs/SISTEM_YETENEKLERI.md` EA/forex bot mimarisiyle aşama aşama karşılaştırma ve sistemin yapabildikleri/yapamadıkları belgelendi
- `::DEV237/238` Eksik stratejilerden grid (ızgara) ve arbitraj tarayıcı eklendi: 3 borsa kamuya açık fiyatı, net spread ölçümü, kağıt sinyal; "Grid & Arbitraj" sayfası — 4/4 test, NO-GO
- Kullanıcı geri bildirimi: "simülasyon istemiyorum, gerçek veri/gerçek ölçüm istiyorum" — kaldıraç simülatörü kaldırıldı; bundan sonra yeni simülatör eklenmeyecek, gerçek fiyat ve gerçek defter ölçümleri sunulacak
- `::DEV240` Sermaye Rotasyonu: gerçek Binance TR hesabından TRY ₺24.408 + BNB 0.02336 (~₺855) okundu, toplam ~₺879.70; gerçek fiyat/olasılıkla parçalı hedef planı üreten modül ve sayfa — 5/5 test, emir YOK
- Gerçek veri ölçümü (1.600 saatlik mum, 99 geçiş): rotasyon -%39.12, BNB HODL -%14.87 → rotasyon 24.25 puan daha kötü; senaryo UYGULANMADI, kanıt raporu yazıldı — NO-GO
- `docs/KURAL_VERME_KILAVUZU.md` "şu olursa al / bu olursa bekle / şuna gelirse sat" komutlarının Kurallarım sayfasında nasıl verileceğini örneklerle anlatıyor
- `::DEV241` Coin kataloğu 5'ten 530 gerçek coine çıkarıldı (TR 30 + global USDT pariteleri); fiyat 1dk mumdan 60 sn önbellekle güncel, popup'da son güncelleme saati — 4/4 test, QA 38 sayfa temiz
- `::DEV242` Kapsamlı Tarama: 530 coinin tamamı paralel taranıp fiyat/olasılık/oynaklık/likidite ölçülüyor; düşük hacimli adaylar ayrı listeleniyor, otomatik emir yok — 3/3 test
- `::DEV243` Tek sefer onaylı OTONOM gerçek mod: kullanıcı "OTONOM MODU BAŞLAT" ile açar; motor BTC/ETH/BNB/XRP/SOL için sınırlar (₺100/gün, 2 emir, 24s) içinde kendi emrini verir, süre dolunca kendiliğinden kapanır, kill-switch üstün — 7/7 test; varsayılan NO-GO korundu
- `::DEV244` Acil Denetim sayfası: K/Z panosu, 72 saatlik inceleme raporu ve "HERŞEYİ SAT / TRY'YE GEÇ" acil düğmesi (onay ifadesi + tüm yolların kilitlenmesi) — 4/4 test, QA 40 sayfa temiz
- Not: Meta AI bu turda yanıt vermedi; çift inceleme GeminiRED→kanıt→ONAY döngüsüyle sürdü.
- Not: `::DEV49` için Gemini gerçek QR görselini önerdi, Meta durum takibini seçti; QR görseli `::DEV50` olarak uygulandı
- Döngü: internet araştırması → Meta + Gemini dönüşümlü onay → TEK modül → hedefli test → tam `dogrula.py` → derleme → paket → sıradaki modül.
- Replay fingerprint: `bd73f2aa8071` · Aktivite ibaresi: `ui/agent_status.py` (sidebar + KÂR MERKEZİ, 120 sn bayatlık eşiği).

## Çalışma prensipleri (uyuluyor)
1. Merkezi hafıza: 3 dosya her işlem öncesi okunur, değişiklik işlenir.
2. Kısır döngü yasağı: aynı kodu iki kez denememek; kök neden → hata logu → farklı yöntem.
3. Hassas senkronizasyon: WebSocket/gerçek zamanlı dinleyici + sunucu tarafı kilit/idempotency.
4. Test etmeden ilerleme: her modüle min 2 test (happy + fail-closed) + simülasyon.
5. Meta denetimi: büyük modül sonrası rapor + açık onay.

## Mevcut mimari (GEÇİCİ — anayasaFlutter'a geçiş diyor)
- `streamlit_app.py` (28 sayfa) + `app_pages/` + `ui/` (302 modül) + `tests/` (198 test dosyası)
- Android: WebView kabuğu APK (12.686 byte) — artık ilk açılışta adres giriyor, sabit IP YOK
- Windows: PyInstaller EXE + Inno Setup kurulum
- İki cihaz: `ui/mirror_sequence.py` dosya tabanlı `pending→seen→done`, 2 sn heartbeat
- Dağıtım: `C:\Users\hakan\Desktop\HSC_APP_PAKETI`

## ADIM 1 — TAMAMLANDI (Meta ::ANAYASA1 onayıyla)
- `docker-compose.yml`: api + timescaledb + redis + worker (4 servis, secret `.env`'den)
- `backend/app/main.py`: FastAPI + Uvicorn + `/health` + `/health/ready` + `/ws` echo
- `backend/app/core/config.py`: DSN/URL yalnızca bağlantı için; `safe_summary()` secret sızdırmaz
- `backend/app/db/connections.py`: TimescaleDB/Redis ping, fail-closed (`False`), istisna sızmaz
- `backend/requirements.txt`: Linux/Docker için pinli (uvloop dahil; Windows'ta main.py asyncio'ya düşer)
- `requirements.lock.txt`: 104 sabit sürüm (Windows geliştirme ortamı)
- **Testler:** `tests/test_backend_step1.py` 5/5 PASS · gerçek sunucu `/health` 200 + kontrat doğrulaması · gerçek WS echo PASS
- Binance / grid / UI **yok** — Adım 2 için Meta onayı bekleniyor.

## Hedef mimari (ANAYASA v1.0 — Adım 1 dışında henüz başlanmadı)
- Backend: FastAPI + Uvicorn + uvloop, TimescaleDB, Redis 7, WebSocket + Outbox
- İstemci: Flutter 3.24+ (tek kod, Windows + Android)
- Kilit: Redis `SET NX PX` + fencing token · Idempotency: deterministik `client_order_id`
- **Adım 1 BEKLİYOR:** `docker-compose.yml` + `backend/app/main.py` iskeleti
  (`/health` 200 + `/ws` echo + DB/Redis bağlantı yapılandırması), pytest doğrulaması.
  Meta onayı alınmadan Adım 2'ye geçilmez.

## Tamamlanan görevler (son oturum, hepsi Meta onayıyla)
| # | Görev | Kanıt |
|---|---|---|
| 1 | Ayna komutlarına GERÇEK etki + fail-closed/idempotent | 13 test; iki sekmede 4 buton; mobil→PC #19 `done` + PC ANA PANEL'e geçti |
| 2 | KÂR MERKEZİ kanıt bloğu sözleşmeleri (6 alan + 2 atama/import) | 6 regresiyon testi; caption 90→141; 0 "yüklenemedi" |
| 3 | Yedek Al butonu gerçek `create_backup()` + restore_test iki form | 4 test; 4/4 dosya geri yüklendi |
| 4 | `requirements.lock.txt` (97 sabit sürüm) | pin testi geçti |
| 5 | Ağa çıkmayan alarm drill'i (`ui/notify.py`) | 2 test; 0/3 kanal (yapılandırma yok, beklenen) |
| 6 | Android APK: adres ekranı + SharedPreferences + geri tuşu dialog + LOAD_NO_CACHE | `adb install -r` Success (Android 17); gerçek açılış + MOBİL kimliği |
| 7 | Android kurulum kılavuzu genişletildi | `HSC_APP_PAKETI/Android/README.md` |
| 8 | `tr_candles.fetch()` 1 retry + `LAST_ERROR`/`ERROR_COUNT` | 2 test + test_p1_data 12/12 |
| 9 | 3 takip dosyası oluşturuldu (anayasa + durum + hata logu) | bu dosyalar |

## Son doğrulama kanıtı
- `pytest 992 passed, 3 skipped` (gerçek servis testleri env kapalı) · `run_all 70/70` · `dogrula.py 14/14 PASS` · 28 sayfa AppTest · `health ok` · verify 173.34 sn
- Performans bütçesi: 10 kayıt / 0 aşım · son verify 203.89 sn / 300 sn (emülatör kapalıyken)
- replay fingerprint: `cae56ff454e8`
- Denetim paketi: 86 dosya / 178.623 byte · APK SHA256 `F36E6381E05CA4E139B1912379A6ABDF1E4F8D1BC0561289B35743DF80341ED2`
- EXE: 107.459.087 byte · Inno Setup kurulumu güncel

## Dış denetim (API key YOK, tarayıcıdan — kullanıcı yönergesi)
- `ai_bridge.py` tarayıcı moduna geçirildi: Google AI Mode + Meta AI sekmeleri, API key gerekmez.
- Google AI Mode (1. öncelik): gerçek Redis/TimescaleDB Docker entegrasyonu — mock SET NX PX/Lua/TTL ve DB transaction'ı simüle edemez → **yapıldı, 2/2 PASS**.
- Meta ::DENETIM1 (1. öncelik): Flutter Windows + Android gerçek WS çift cihaz testi — unit/mock kanıtı kağıt üstünde kalır → **ORK-7 sürüyor**.
- İki yanıt `.ai_orchestrator/reviews/` altına kaydedildi.

## Otonom orkestra modülleri (yeni yönerge, kendi kendini denetleyerek)
- `.ai_orchestrator/` klasörü + 3 canlı durum dosyası + `ai_bridge.py` kuruldu.
- `ai_bridge.py --status`: 0 anahtar, ağa çıkmadı; `.env` bir kez girilmeli (GEMINI_API_KEY / META_API_KEY / OPENAI_API_KEY).
- ORK-1: `backend/app/core/lock.py` (SET NX PX + fencing + Lua release) + `idempotency.py` (deterministik id, duplicate RED) — 6/6 test.
- ORK-2: `backend/app/core/protocol.py` + `/ws/seq` (broadcast + ack; done yalnızca etki sonrası) — 4/4 test.
- ORK-3: `backend/app/workers/outbox.py` (yayın düşerse kayıp yok, catch-up sıralı) — 3/3 test.
- Toplu: 18/18 PASS. ORK-4 Flutter iskeleti: `app/pubspec.yaml` + `lib/core/protocol.dart` + `ws_client.dart` + `main.dart` + `test/protocol_test.dart`; `flutter test` 3/3 PASS; pubspec.lock üretildi. Windows + APK release derlemeleri sürüyor.

## Son doğrulama (::DEV101, tamamlandı)
- `pytest 1243 passed / 5 skipped` · `run_all 70/70` · `dogrula.py 14/14 PASS` · `health ok`
- Replay fingerprint `c6e36b9dc2e5` (eşleşiyor)
- EXE 108.251.480 byte (streamlit_app.py + mobil erişilebilirlik + karar kartları + önceki modüller gömülü) + Inno Setup güncel · APK 52.423.636 byte · Flutter Windows release güncel
- Tam QA: 29 Windows sayfası / 0 hata · 49 endpoint / 0 hata · sayfalarda NO-GO görünür · Flutter 74/74 · teknik yol sızıntısı 0
- Canlı kurulum testi (2026-11-26): backend + Streamlit yeniden başlatıldı; tarayıcıda sihirbaz uçtan uca kullanıldı (bağlantı → okunabilir SMS → kopyala → QR → 4 adım → durum); HTTP verify/indirme/tek kullanımlık RED doğrulandı; 4/4 arka plan modülü aktif, kapı kilitli
- Gerçek ortam smoke: `verdict: PASS` / NO-GO kilidi kapalı / `live_allowed: false`
- Test izolasyonu: portföy defteri 1 gerçek sembol, sentetik test kaydı YOK

## Devam eden / bekleyen işler
- **Meta onayı bekleniyor:** ::ANAYASA1 sorusu beste hazır — Adım 1 (FastAPI iskeleti) için EVET/HAYIR.
- **İzleme modu KALDIRILDI (kullanıcı talimatı, 2026-11-25):** 7 gün bekleme kuralı yok; geliştirme kesintisiz devam eder. Gün 1-2 kayıtları `reports/IZLEME_7GUN.md` içinde kanıt olarak durur. Emülasyon + verify aynı anda YASAK kuralı korunur.
- Kullanıcı notu (8. metrik): kullanıcı bir sorun bildirmedi.

## Onay disiplini
Kod değişikliği yalnızca Meta'dan açık `EVET` + gerekçe sonrası yapılır. Onaysız değişiklik YOK.
