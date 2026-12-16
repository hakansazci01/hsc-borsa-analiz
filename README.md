# HSC Borsa Analiz

> Borsa İstanbul (BIST) hisseleri için gerçek veriyle çalışan, açıklanabilir ve risk odaklı alım/satım karar destek paneli.

> **DURUM: KANITA BAĞLI OTONOM — ŞU AN GERÇEK ALIM KAPALI (NO-GO).**
> Gerçek emir yetkisi insan onayı/tıklamasıyla açılmaz. `ui/otonom_yetki.py`
> yalnızca sistemin kendi ölçtüğü kanıt — istatistiksel edge, maliyet sonrası
> net expectancy, taze veri, temiz risk frenleri ve makine denetimi — geçtiğinde
> GERÇEK ALIM'ı kendisi açar; kanıt düşünce anında kapatır. Şu an ölçülmüş kanıt
> NO-GO olduğu için gerçek alım kapalıdır. `kill-switch` / `HALT` her zaman
> üstünlük sağlar. Açık pozisyonların stop/kâr/rotasyon satışları bu yetkiye
> BAĞLI DEĞİLDİR; sermaye koruması her zaman çalışır.
> Yatırım tavsiyesi değildir; kâr garantisi verilmez.

## Hızlı başlangıç (indirdikten sonra)

1. **Python 3.10+** kurulu olsun (3.12 önerilir; kurulumda "Add Python to PATH").
2. `calistir.bat` dosyasına çift tıkla. İlk açılışta sanal ortamı ve bağımlılıkları kendisi kurar.
3. Açılan `http://localhost:8501` sayfasında **Kayıt ol** sekmesinden hesap oluştur.
4. Kendi **Binance TR** API anahtarını paneldeki ilgili ayar ekranından (ya da
   `.streamlit/secrets.toml` içindeki `[binance_tr]` bölümünden) gir. Anahtar olmadan da
   uygulama **paper-only** çalışır; gerçek emir gönderilmez.
5. (İsteğe bağlı) Telegram / ntfy / e-posta bildirimlerini Ayarlar sayfasından ekle.
6. Telefon için: çalışan panelden APK indir (`http://<PC-IP>:8010/apk`) ya da
   `app/` dizininde `flutter build apk --release`.

Gerçek emir kapısı varsayılan olarak **KAPALIDIR (NO-GO)**; kanıt eşikleri geçmeden açılmaz.

Testleri koşmak için (isteğe bağlı):

```bat
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest tests -q
```

HSC Borsa Analiz; bir komut satırı sinyal botundan evrilen, tarayıcıdan kullanılan bir **Streamlit** uygulamasıdır. Canlı fiyat (WebSocket), KAP bildirimleri, teknik göstergeler, piyasa rejimi ve istatistiksel doğrulama araçlarını tek çatı altında toplar.

![Logo](docs/screenshots/logo.png)

## Öne çıkanlar

- **Akıllı Panel:** Açılışta sade 3 adım — piyasa durumu, tek net karar (AL/BEKLE/SAT + sade gerekçe), kurgusal portföy. BIST 100 rejimine göre *hangi yöntemin kullanılacağını* önerir. 48 sayfanın tamamı her zaman açık sol menüde düz butonlar olarak görünür; açılır "daha fazla" menüsü yoktur.
- **Sade dil sözlüğü:** RSI, MACD, Monte Carlo, R çarpanı gibi 20 teknik terimin panelde tek tıkla açıklaması
- **Fail-closed veri kapısı:** Her sinyal gösterilmeden önce fiyat geçerliliği, kaynak, tazelik ve anomali kontrollerinden geçer. Doğrulanamayan veride AL/SAT **bastırılır** ve BEKLE'ye çekilir. Yan menüdeki **kill switch** ile tüm sinyaller anında kapatılabilir.
- **Fiyat verisi bütünlüğü / karantina:** Bedelsiz-bedelli-temettü kaynaklı düzeltilmemiş olabilecek fiyat sıçramaları, oran ve hacim olmak üzere **iki bağımsız sinyal**le aranır. Şüphe tespit edilirse hisse **karantinaya alınır**, sinyal ve backtest bastırılır; kullanıcıya nedeni açıkça gösterilir. Kaynak doğrulanmadan otomatik düzeltme yapılmaz (çift düzeltme riski).
- **Olay riski koruması:** Yüksek önemli TCMB/TÜİK/Fed olayları için ±15 dakikalık savunma penceresi; bu bir **risk filtresidir**, asla işlem sinyali üretmez. Takvime ulaşılamazsa "manuel kontrol" uyarısı verilir.
- **Piyasa genişliği:** Gecikmeli tarama verisinden yükselen/düşen sayısı, medyan değişim ve momentum genişliği hesaplanır; kapsam düşükse yorum yapılmaz. Bağlam amaçlıdır, sinyal değildir.
- **Karar denetim kaydı:** Her karar/yanıt, hangi veri ve doğrulama sonucuyla üretildiyse o şekilde yerel, eklemeli ve idempotent bir JSONL kayda yazılır (aynı veri iki kez kaydedilmez).
- **Birleşik hareket sistemi:** Stripe/Linear/Material 3 ilkeleriyle tek bir token katmanı (120/200/260ms, ease-out), aşamalı kart girişleri, transform/opacity tabanlı iskelet yükleyiciler, odak halkaları ve tam `prefers-reduced-motion` desteği.
- **İlk kullanım bilgilendirmesi:** İlk girişte metodoloji, veri gecikmesi ve sistemin sınırlarını anlatan bir pencere açılır; "Anladım" ile kabul yerel denetim kaydına işlenir.
- **Türkçe finans biçimlendirme:** Para, yüzde ve R değerleri `1.234,50 ₺`, `+%1,26`, `+2,15R` biçiminde gösterilir. BIST seans fazları (açılış açık artırma, 1./2. seans, öğle arası, kapanış sonrası) ayrıca gösterilir; öğle arasında yönlü işlem önerisi verilmez.
- **İnsan odaklı AI asistanı:** Hisse analizinin ötesine geçer — *"Portföyümü incele"*, *"Neden bu sinyal?"*, *"Riskim ne?"*, *"Verinin kaynağı nedir?"* sorularını anlar; lehte/aleyhte kanıt ve geçersizleştirici koşullar üretir; emir/kesinlik/canlı fiyat/tahmin isteklerini reddeder; her yanıttan sonra bağlamlı takip soruları önerir. Gemini anahtarı yoksa deterministik yerel özet devreye girer.
- **Yönlendirici yardım:** Giriş ekranında ve her sayfada küçük açılır paneller ("Bilgileri nereye gireceğim?", "Nasıl kullanılır?"), 5 adımlı animasyonlu rehber penceresi ve hisse seçildiğinde görünen kısa onay animasyonu
- **Görsel güven katmanı:** İki panelli giriş ekranı; solda animasyonlu marka paneli, **gerçek BIST 100 (XU100) günlük verisinden** üretilen animasyonlu mum grafiği (borsapy; veri yoksa grafik gösterilmez, sahte veri üretilmez), 4 istatistik kartı (804 hisse / 18 araç / 1 dk canlı mum / 0 gerçek emir), dürüst "Neden HSC?" övgü metinleri ve Material ikonlu güven rozetleri (şifre korumalı, canlı veri, rejim analizi, paper-only)
- **Anlık işlem terminali:** Tek ekranda net **ŞİMDİ AL / BEKLE (~dk) / ŞİMDİ SAT** kartı. 1 dakikalık canlı mumlardan 5m/15m EMA9/20, VWAP, RSI7 ve hacim tetikleyicileri; seans/KAP filtreleri; oynaklık ve tetikleyici mesafesinden **bekleme aralığı**; açık kurgusal pozisyon için **SAT uyarıları**; karar değişince tek seferlik bildirim. Seans dışında ve veri doğrulanamazsa süre tahmini üretilmez, işlem önerisi bastırılır.
- **Fiyat seviyesi alarmları:** Kullanıcı "THYAO ₺X üzerine çıkarsa / altına inerse" kuralı kurar; koşul gerçekleşince mevcut kanallardan **tek seferlik, gecikmeli veri uyarısı** gider. Alarm bir işlem sinyali değildir; kullanıcı başına yerel JSON'da saklanır ve veri sıfırlanınca temizlenir.
- **Kurgusal takip stop (trailing stop):** Açık pozisyonun girişinden bu yana görülen tepe fiyat üzerinden ATR/oryansal takip stop hesaplanır; stop, hedef veya takip stop tetiklenirse **SAT önerisi ve nedeni** gösterilir. Tamamen simülasyondur, otomatik satış yapılmaz.
- **İşlem ajansı:** Rejime göre ağırlıklandırılmış 9 zaman dilimi uyumu, tam işlem planı (giriş / ATR stop / 1.5R-2.5R-4R hedefler / Kelly+volatilite boyutu / ufuk / geçersizleme)
- **Akıllı karar motoru:** AL / BEKLE / SAT trafik lambası, faktör katkı grafiği, gerekçeler
- **Gelecek K/Z projeksiyonu:** 1/5/20 günlük Monte Carlo bantları, stop/hedef olasılıkları, benzer sinyallerin MFE/MAE profili
- **BIST tarayıcı:** 804 kayıtlı hissenin tamamı ~0.3 sn'de taranır; çoklu seçim kalıcıdır
- **Bilimsel doğrulama:** Deflated Sharpe Ratio, PBO/CSCV, permütasyon testi, purge+embargo'lu walk-forward, Brier kalibrasyonu
- **Bildirimler:** ntfy.sh (hesapsız), Telegram ve e-posta; yalnızca karar **değiştiğinde** tek seferlik bildirim
- **Kullanıcı hesapları:** PBKDF2 hash'li şifre, kullanıcıya özel ayarlar / kurgusal portföy / sinyal geçmişi
- **Şeffaf sinyal performans defteri:** Kapanan her kurgusal sinyal giriş / stop / hedef / çıkış ve **R çarpanı**yla kaydedilir; kazananlar *ve* kaybedenler aynı tabloda, kümülatif R eğrisi, drawdown, kazanma oranı, kâr faktörü ve beklentiyle birlikte gösterilir. Komisyon / spread / kayma varsayımlarıyla **maliyet sonrası R** ayrıca hesaplanır
- **Veri kaynağı ve tazelik:** Akıllı Panel'de kotasyon kaynağı, veri yaşı ve ~15 dk gecikme uyarısı rozetlerle gösterilir; eski veri ayrıca işaretlenir
- **Risk merkezi:** Rejim tespiti, Kelly boyutu, Monte Carlo zarar olasılığı, korelasyon ve çeşitlendirme

## Ekran görüntüleri

![Teknik analiz grafiği](docs/screenshots/01-teknik-analiz.png)
![Sinyal ve göstergeler](docs/screenshots/02-sinyal-grafik.png)
![Backtest sermaye eğrisi](docs/screenshots/03-backtest-grafik.png)

## Sayfalar

| Sayfa | Açıklama |
|---|---|
| **Akıllı Panel** | Sade giriş ekranı: rejim yönlendirici, tek karar kartı, portföy özeti |
| Anlık sinyal | Canlı 1 dakikalık mumlardan tetikleyici tabanlı AL/SAT |
| İşlem ajansı | Tam işlem planı, ön kontroller, güven kalibrasyonu |
| Sinyal terminali | 8 hisseye kadar 15 sn'lik canlı sinyal matrisi ve değişim bildirimleri |
| BIST tarayıcı | 804 hissenin teknik filtrelerle taranması |
| İşlem botu | Sohbet tarzı analiz, çoklu hisse, AI yorumu, manuel emir taslağı |
| Canlı işlem | Anlık kotasyon, KAP haberleri, gösterge panelleri |
| Hesabım | Kurgusal portföy, 15 dk net K/Z tablosu, veri sıfırlama |
| Sinyal performansı | Şeffaf sonuç defteri, R çarpanı, kümülatif eğri, kazanma/kâr faktörü/beklenti |
| Akıllı risk merkezi | Rejim, Kelly, Monte Carlo, portföy riski |
| Strateji laboratuvarı | Walk-forward, parametre duyarlılığı, bilimsel doğrulama |
| Denetim ve doğrulama | Yapılandırma doktoru, API rehberi, gerçek para kontrol listesi |
| Piyasa analizi | İzleme listesi taraması, ekonomik takvim |
| Hisse detayı | Fiyat/EMA/SMA/Bollinger, hacim, RSI, MACD, backtest |
| Portföy ve test | Dağılım önerisi ve getiri karşılaştırması |
| Ayarlar | Semboller, eşikler, ağırlıklar, risk, bildirimler, koruma kuralları |
| Olasılık Portföyü | Olasılığa göre parçalı dağıtım; yükselişte tut, düşüş öngörüsünde sat (kağıt mod, NO-GO) |
| SİSTEM DURUMU | Çalışıyor mu / ne test edildi / ne edilmedi / her menü ne yapıyor — kullanıcıya net bilgi |
| Kullanıcı Kararı | Analizlere rağmen gerçek para isteyen kullanıcı için bilinçli karar kaydı (kapıyı açmaz) |
| Akıllı Yaptırımlar | Coin bazlı net beklenti, güven aralığı, drawdown ve kademeli kısıt kararları |
| Kurallarım | Kullanıcı koşullu al/sat/bekle kuralları, limitler ve tetiklenme hatırlatmaları |
| Grid & Arbitraj | Izgara stratejisi ve borsalar arası fiyat farkı tarayıcısı (kağıt, NO-GO) |
| Sermaye Rotasyonu | Gerçek hesap bakiyesi ve gerçek fiyatlarla parçalı hedef dağılım planı |
| Kapsamlı Tarama | Tüm coinlerin gerçek verisiyle taranması (düşük hacimli adaylar dahil, NO-GO) |
| Acil Denetim | Kâr/zarar panosu, 72s rapor ve HERŞEYİ SAT / TRY'YE GEÇ acil düğmesi |

## Kurulum

```powershell
git clone https://github.com/hakansazci01/hsc-borsa-analiz.git
cd hsc-borsa-analiz
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt   # testler icin
```
Tek seferlik arayüz: `.venv\Scripts\python.exe -m streamlit run streamlit_app.py`
Tüm süreçler (canlı): `.venv\Scripts\python.exe launch_all.py`

### Windows - tek tıkla başlatma

1. Python 3.10+ kurulu olmalı (kurulumda **Add Python to PATH** işaretli olmalı): https://www.python.org/downloads/
2. Depoyu indirip `calistir.bat` dosyasına **çift tıklayın**

İlk çalıştırmada .bat sanal ortamı ve gerekli paketleri otomatik yükler (İnternet gerekir). İkinci çalıştırmada doğrudan açılır. Tarayıcı otomatik açılmazsa `http://localhost:8501` adresine gidin.

> Mac/Linux için elle kurulum gerekir: `python3 -m venv .venv`, `source .venv/bin/activate`, `pip install -r requirements.txt`, `streamlit run streamlit_app.py`.

İlk açılışta **Kayıt ol** sekmesinden bir kullanıcı oluşturun. Şifreler PBKDF2-HMAC-SHA256 ile tuzlanarak saklanır; düz metin tutulmaz. Harici API anahtarı **gerekmez**; canlı veri için internet bağlantısı gerekir. İlk girişte sistemin sınırlarını anlatan bilgilendirme penceresi açılır; "Anladım" ile kabul edilen durum denetim kaydına işlenir.

**Geliştirme / test kurulumu:** `pip install -r requirements-dev.txt` (pytest dahil). Testleri `python tests/run_all.py` (hızlı birim/kontrat testleri) ve `python -m pytest tests/test_app_flow.py -q` (giriş + 48 sayfa AppTest) ile çalıştırabilirsiniz. `.github/workflows/ci.yml` her push'ta derleme, içe aktarma (import) çözümlemesi, testleri, **48 sayfanın tamamı için AppTest** ve genişletilmiş gizli anahtar taramasını çalıştırır. Test sayısı sabit değildir; güncel sayıyı `python tests/run_all.py` çıktısından okuyun.

### Test, canlıya alma ve geri dönüş (gerçek komutlar)

**Test (repo kökünden; kökten toplama hatası için `tests` yolu verilir):**
```powershell
.venv\Scripts\python.exe -m pytest tests -q --ignore=tests/test_exe_embedding.py --ignore=tests/test_final_integrity.py
.venv\Scripts\python.exe -m pytest tests/test_p0_74_2fa.py -q
cd app; flutter test
```

**Canlıya alma (yerel Windows):**
```powershell
.venv\Scripts\python.exe launch_all.py
# kanit:
curl.exe -s http://127.0.0.1:8010/health
curl.exe -s -o NUL -w "%{http_code}" http://127.0.0.1:8501/
```

**Sunucu (AWS) — push YOK, bundle ile:**
```powershell
git bundle create p0.bundle <sunucudaki-sha>..p0-edge-gate
scp -i ~/.ssh/hsc_aws p0.bundle ubuntu@13.60.38.51:/tmp/
ssh -i ~/.ssh/hsc_aws ubuntu@13.60.38.51 "cd /home/ubuntu/hsc-borsa-analiz && git stash push -u -m yedek && git fetch /tmp/p0.bundle p0-edge-gate && git merge --ff-only FETCH_HEAD && nohup .venv/bin/python launch_all.py >/tmp/launch.out 2>&1 &"
```

**Geri dönüş:**
- Yerel kod: `git log --oneline -5` → `git revert <sha>` (geçmişi bozmadan) veya kaydedilmemiş iş yoksa `git reset --hard <önceki-sha>`.
- Süreçler: `launch_all.py` her açılışta eski kopyaları kapatıp yeniden başlatır; aynı komutu tekrar çalıştırmak geri döner.
- Sunucu: `/home/ubuntu/hsc-borsa-yedek/<tarih>/` altındaki `kod.tar.gz`, `calisma.patch`, `backend-config.yaml` → `git checkout <eski-sha>`, dosyaları geri koy, `launch_all.py`.
- `KILL_SWITCH` kodu tarafından SİLİNMEZ; yalnız insan `CANLI-EMIR-ONAYLIYORUM` ifadesi + ortam onayıyla kaldırır (`ui/kill_switch.py`).

### API anahtarları (opsiyonel)

```bash
copy .streamlit\secrets.toml.example .streamlit\secrets.toml
```

Ardından `.streamlit/secrets.toml` içine kendi anahtarlarınızı girin veya uygulamadaki **Ayarlar → Bildirim kanalları / API rehberi** bölümünü kullanın. **Anahtarlar hiçbir zaman depoya eklenmemelidir.** Tüm servisler opsiyoneldir; anahtar olmadan uygulama çalışır.

## Nasıl çalışır? — İlk kullanım akışı

1. **Giriş:** Uygulama açılınca **Kayıt ol** ile kullanıcı adı/şifre oluşturun. Verileriniz (ayarlar, kurgusal portföy, sinyal geçmişi) bu kullanıcıya özel saklanır.
2. **Akıllı Panel:** Açılış sayfasında önce piyasa durumunu görün; size önerilen yöntemi ve "Bugün ne yapmalı?" önerisini okuyun. Hisse seçip tek net karar kartını inceleyin. Detay isterseniz sol menüdeki diğer araç butonlarını kullanın.
3. **Hisse seçimi:** **Ayarlar → İzleme listesi** veya **BIST tarayıcı** sayfasından ilgilendiğiniz hisseleri seçin. BIST'te kayıtlı 804 hisse aranabilir.
4. **Sinyal alma — üç yol:**
   - **Anlık sinyal:** seans içinde 1 dakikalık canlı mumlardan EMA9/20 + VWAP + RSI7 + hacim tetikleyicileriyle anlık AL/SAT,
   - **İşlem ajansı:** bir hisse için tam işlem planı (giriş, stop, hedefler, boyut, ufuk, geçersizleme),
   - **İşlem botu:** hisse adı veya `THYAO, GARAN, ASELS` gibi çoklu sembollerle sohbet tarzı analiz.
5. **Kararı okuma:** Trafik lambası **yeşil = AL, sarı = BEKLE, kırmızı = SAT**. Puan, güven skoru ve "neden" gerekçeleri aynı ekrandadır.
6. **Kurgusal işlem:** AL/SAT sinyalinde **Kurgusal pozisyon aç** ile paper portföye ekleyin; **Hesabım** sayfasında stop/hedef/sinyal değişimine göre SAT önerilerini ve 15 dakikalık net K/Z tablosunu izleyin.
7. **Sonuçları görün:** Pozisyonu kapattığınızda sonuç otomatik olarak **Sinyal performansı** defterine R çarpanıyla işlenir; kazanma oranı, kümülatif R eğrisi ve drawdown burada güncellenir.
8. **Bildirim (opsiyonel):** Ayarlar'dan ntfy/Telegram/e-posta kanalını açın; **karar değiştiğinde** tek seferlik bildirim gider.

**Seans:** BIST 10:00–18:00 (hafta içi). Piyasa kapalıyken sinyaller bilgilendirmedir, kurgusal işlem düğmeleri devre dışıdır.

```mermaid
flowchart LR
    A[TradingView WebSocket<br/>Canlı fiyat + 1 dk mum] --> D[Sinyal Motoru]
    B[KAP / EconomicCalendar] --> D
    C[yfinance / borsapy<br/>Günlük OHLCV] --> D
    D --> E[Karar: AL / BEKLE / SAT]
    D --> F[Güven + Gerekçeler]
    E --> G[Streamlit Sayfaları]
    E --> H[Risk Motoru<br/>Kelly / Monte Carlo / Rejim]
    E --> I[Bildirimler<br/>ntfy / Telegram / E-posta]
    H --> G
    I --> J[Kullanıcı]
    G --> J
```

## Şeffaf sinyal performans defteri

Kapanan her kurgusal pozisyon otomatik olarak `users/<kullanici>/performance.jsonl` dosyasına işlenir. Kayıtta giriş, stop, hedef, çıkış, R çarpanı, yüzde K/Z, güven ve hem giriş hem çıkış gerekçesi bulunur. **Kazananlar ve kaybedenler aynı yöntemle hesaplanır**; sonradan seçilmiş veya gizlenmiş sonuç yoktur.

**R çarpanı**, kâr/zararın alınan riske (stop mesafesine) oranıdır: giriş 100 ₺, stop 95 ₺, çıkış 110 ₺ ise sonuç **+2R**'dır. Farklı fiyat ve oynaklıktaki hisseleri adil karşılaştırmak için kullanılır. Stop mesafesi yoksa ayarlardaki zarar-durdurma yüzdesi kullanılır ve hangi yöntemin uygulandığı kayıtta belirtilir.

**Sinyal performansı** sayfasında şunlar gösterilir:

- Özet KPI'lar: kapanan sinyal sayısı, kazanma oranı, net R, ortalama R, kâr faktörü, maksimum düşüş (R)
- Kümülatif R eğrisi ve zirveden düşüş (drawdown) grafiği
- Tüm kapanan sinyallerin tablosu (kayıplar dahil), CSV olarak indirilebilir
- Hisse ve yön bazında performans dökümü

> Bu defter kurgusal sinyallerin kaydıdır. Yeni kayıtlarda **komisyon, spread ve kayma varsayımları** (Ayarlar → Risk) maliyet olarak düşülür ve "Maliyetleri dahil et" anahtarıyla brüt/net arasında geçiş yapılabilir. Eski kayıtlarda maliyet alanı yoksa net = brüt kabul edilir. Swap/finansman maliyeti modellenmez; bunlar gerçek dolum garantisi değildir. Geçmiş performans gelecek sonuçların güvenilir göstergesi değildir. Yüksek kazanma oranı tek başına yeterli değildir; kâr faktörü ve beklentiyle birlikte okunmalıdır.

## Akıllı Panel ve sadeleştirilmiş menü

Açılış sayfası **Akıllı Panel**'dir. Amaç teknik karmaşıklığı kullanıcıdan gizlemek değil, önce doğru soruyu sormaktır:

1. **Piyasa durumu:** BIST 100 rejimi (yükseliş / düşüş / yatay / oynak) sade dille gösterilir ve *hangi yöntemin uygun olduğu* önerilir. Örn. oynak piyasada pozisyon küçültüp kısa vadeli tetikleyicilere yönlendirir, düşüşte yeni alım yerine risk yönetimini önerir.
2. **Tek net karar:** Seçilen hisse için AL / BEKLE / SAT, güven skoru, 2 cümlelik sade gerekçe ve giriş/stop/hedef seviyeleri tek kartta toplanır. "Bugün ne yapmalı?" önerisi izleme listesinin tamamını tarayıp tek aday çıkarır; aday yoksa açıkça **BEKLE** der.
3. **Kurgusal portföy:** Açık pozisyon, açık K/Z, kapanan sinyal ve net R birlikte görünür.

Sol menü **varsayılan olarak açık** gelir ve **48 sayfanın tamamı** gruplandırılmadan dikey butonlarla listelenir (Akıllı Panel'den Portföy ve test'e kadar); "Gelişmiş analizler" veya "N sayfa daha" gibi bir açılır grup yoktur. Pencere genişliğinden bağımsız olarak tüm sayfalar erişilebilir. **Hiçbir sayfa kaldırılmadı.** Panelin altındaki **"Teknik terimler sade dille"** bölümü 20 terimi günlük dille açıklar.

### Yönlendirici yardım ve animasyonlar

- **Küçük popup'lar:** Giriş ekranındaki *"Bilgileri nereye gireceğim?"*, Akıllı Panel'deki *"Rozet ne demek?" / "Nasıl kullanılır?" / "Nasıl hesaplanır?" / "Bu sayılar ne?"* ve Ayarlar'daki *"Nereye ne yazmalı?"* düğmeleri tıklanınca açılır, tekrar tıklanınca kapanır.
- **5 adımlı rehber:** Üstteki **Rehber** düğmesi kayıt → izleme listesi → piyasa durumu → karar kartı → sonuç defteri akışını anlatan bir pencere açar. **İleri / Geri** ile adımlar arasında gezinilir; pencere kapanmadan ilerler.
- **Animasyonlar:** Rehber kartı yumuşak geçişle belirir, rozetler ve onay mesajları kısa bir parlama efektiyle gösterilir. Hisse seçtiğinizde *"THYAO seçildi · karar kartı güncellendi"* bildirimi animasyonlu olarak çıkar. Hareket azaltma tercihi (`prefers-reduced-motion`) olan kullanıcılarda animasyonlar devre dışı kalır.

Bu yardım katmanı yalnızca arayüzdür; hiçbir ayarı veya analiz sonucunu değiştirmez.

### Görsel güven ve istatistik katmanı

Fintech arayüz ilkeleri (güven sinyalleri, okunabilir büyük rakamlar, tutarlı kart düzeni, ölçülü mikro-animasyon) temel alınmıştır:

- **Giriş ekranı:** Sol panelde animasyonlu marka alanı, **gerçek BIST 100 (XU100) verisinden** 30 günlük mum + EMA9 grafiği (kaynak ve son tarih etiketli; veri alınamazsa boş bırakılır, asla uydurulmaz), 4 istatistik kartı, **"Neden HSC Borsa Analiz?"** başlıklı sakin ve dürüst övgü metinleri ve canlı durum göstergesi; sağ panelde giriş/kayıt formu. Formun altındaki boşluk **"3 adımda başlayın"** kartları ve **6 özellik kartı**yla doldurulur; sayfanın en altında gerçek veri, istatistiksel doğrulama, risk odağı, şeffaf defter ve "gerçek emir yok" maddelerinden oluşan bir **şeffaflık şeridi** uzanır. Form tek bir net işe odaklanır, yardım tek bir popup'ta toplanır. Grafik izole bir iframe'de render edilir (Streamlit `st.html` SVG etiketini süzer).
- **Güven rozetleri:** Şifre korumalı (PBKDF2), canlı veri, rejim analizi ve paper-only rozetleri Material ikonlarla gösterilir.
- **Akıllı Panel:** Üstte nabız atan "canlı veri" göstergesi, altta güven rozetleri.
- **Animasyonlar:** kartlar aşamalı belirir, ışık topu yavaşça süzülür, canlı nokta nabız atar; `prefers-reduced-motion` tercihinde tüm animasyonlar kapanır. Tüm CSS `hv-` önekiyle sınırlıdır, analiz sonuçlarına etkisi yoktur.

## Sık sorulan sorular ve sorun giderme

| Soru | Cevap |
|---|---|
| Sağ üstteki menü İngilizce mi? | Hayır. Streamlit'in yerleşik menüsü tarayıcıda anlık olarak Türkçe'ye çevrilir: `Rerun` → **Yeniden çalıştır**, `Clear cache` → **Önbelleği temizle**, `Print` → **Yazdır**, `Record screen` → **Ekranı kaydet**. Düğmelerin işlevi değişmez. Üstteki **Menü nedir?** popup'ı her birini ayrıntılı anlatır. |
| "Yayınla / Deploy" penceresi nedir? | Streamlit'in uygulamayı kendi bulutuna (Community Cloud / Snowflake / kendi sunucunuz) yükleme teklifidir. Bu proje **yerelde çalışan paper-only** bir karar destek uygulaması olduğu için bu düğme kaldırılmıştır; yanlışlıkla açılsa bile pencere tamamen Türkçe çevrilir. |
| Uygulama açılmıyor | Python 3.10+ kurulu ve PATH'de mi? `calistir.bat` sanal ortamı/paketleri otomatik kurar; internet gerekir. |
| Tarayıcı açılmadı | `http://localhost:8501` adresine gidin. Port doluysa `streamlit run streamlit_app.py --server.port 8502`. |
| Fiyat/sinyal gelmiyor | İnternet bağlantısını ve seans durumunu kontrol edin. Ücretsiz veri ~15 dk gecikmelidir. |
| Bildirim gelmiyor | ntfy için konuya abone olunduğundan ve Ayarlar'da kanalın açık olduğundan emin olun. Bildirim yalnızca karar değiştiğinde gönderilir. |
| API anahtarı şart mı? | Hayır. Tüm servisler opsiyoneldir; anahtarsız da çalışır. |
| Gerçek emir veriliyor mu? | Kanıt geçtiğinde **evet, insan onayı olmadan**; şu an kanıt NO-GO olduğu için **hayır**. `ui/otonom_yetki.py` edge + maliyet + veri + fren + makine denetimini ölçer; geçince `ui/order_gate.py` üzerinden tek emirlik izin KENDİ armar, düşünce kapatır. İnsan çift kilidi (`config.yaml` + `HSC_ALLOW_REAL_ORDERS`) hâlâ desteklenir ama **gerekli değildir**. Satış/koruma yolu bu yetkiye bağlı değildir. |
| İlk açılışta bir bilgilendirme penceresi çıkıyor | Sistem paper-only olduğunu, verinin ~15 dk gecikmeli olduğunu, yatırım tavsiyesi vermediğini ve bekleme sürelerinin tahmin olduğunu açıklar. "Anladım" ile kabul edince bir daha çıkmaz ve denetim kaydına işlenir. |
| BIST seans fazları neler? | Açılış açık artırma (09:55–10:00), 1. sürekli işlem (10:00–13:00), öğle arası (13:00–14:00), 2. sürekli işlem (14:00–18:00), kapanış sonrası. Öğle arasında ve açık artırmada yönlü işlem önerisi bastırılır. |
| Fiyat verisi neden karantinaya alındı? | Bedelsiz/bedelli/temettü kaynaklı olabilecek bir fiyat sıçraması, hem oran hem hacim sinyaliyle tespit edildi. Kaynağı KAP'tan doğrulayıncaya kadar o hisse için sinyal ve backtest bastırılır. Bu, yanlış düzeltmeyle tüm istatistikleri bozmamak için alınmış temkinli bir önlemdir. |
| Olay riski uyarısı ne anlama geliyor? | Yüksek önemli bir makro olay (TCMB, TÜİK, Fed vb.) öncesi/sonrası ±15 dakikalık pencerede yeni giriş önerilmez. Bu bir işlem sinyali değil, yalnızca risk filtresidir. |
| Veri kapısı (/ fail-closed) nedir? | Her sinyal gösterilmeden önce fiyatın pozitifliği, günlük değişim bandı, alış-satış tutarlılığı, kaynak ve veri yaşı kontrol edilir. Kritik kontrol başarısızsa AL/SAT bastırılır ve **BEKLE** gösterilir — bozuk veriyle "makul görünen" sinyal üretilmez. |
| Sinyalleri nasıl kapatırım? | Sol yan menüdeki **Sinyalleri kapat (kill switch)** anahtarını açın; tüm panellerde kararlar BEKLE'ye çekilir, veri kaybı olmaz. |
| Denetim kaydı nerede? | Akıllı Panel'in altındaki **Karar denetim kaydı** bölümü son kararları, doğrulama seviyesini ve kaynağı gösterir. Kayıtlar `users/<kullanici>/hsc_audit.jsonl` dosyasındadır. |
| Fiyat alarmı ile işlem sinyali aynı mı? | Hayır. Fiyat alarmı yalnızca "şu seviyeye ulaşıldı" bilgisidir, yön önermez ve veri gecikmelidir. İşlem sinyali ise göstergelerin birleşiminden üretilir; ikisi birbirinden ayrıdır. |
| Takip stop otomatik satar mı? | Hayır. Takip stop seviyesi kurgusal olarak hesaplanıp gösterilir; tetiklenirse **SAT önerisi** çıkar. Satışa karar verip uygulamak tamamen kullanıcıdadır; merkezi emir kapısı nedeniyle gerçek emir gönderilmez (paper-only). |
| Anlık işlem terminali ne gösterir? | Seçtiğin hisse için **ŞİMDİ AL**, **BEKLE (yaklaşık dakika aralığı)** veya **ŞİMDİ SAT** der. Hangi tetikleyicinin eksik olduğunu ve ne kadar uzakta olduğunu gösterir. Açık kurgusal pozisyonun için stop/hedef/takip stop/sinyal tersine dönmesi durumunda **SAT uyarısı** çıkar. Karar değiştiğinde (kanallar açıksa) bildirim gider. |
| Bekleme süresi garanti mi? | Hayır. Fiyatın tetikleyici seviyeye uzaklığı ve son dakikalık oynaklıkla hesaplanan **yaklaşık bir aralıktır**. 1 dakikalık mum oluşmakta olabilir; 5m/15m mum kapanmadan koşullar değişebilir. Seans dışında tahmin üretilmez. |
| Bot'a ne sorabilirim? | Hisse sembolü yanında *"Portföyümü incele"*, *"THYAO neden AL?"*, *"Risk profilime uygun muyum?"*, *"Bugün ne değişti?"*, *"BIST 100'a göre nasıl?"*, *"Verinin kaynağı nedir?"* sorularını sorabilirsiniz. Her yanıtın altında bağlamlı takip önerileri çıkar. |
| Bot bana emir veya kesin sinyal verir mi? | Hayır. Emir, kesinlik, canlı fiyat ve yarın tahmini isteyen sorular açıkça reddedilir; bot sizi onaylamak için değil riskleri göstermek için çalışır. |
| Rehberi nereden açarım? | Giriş yaptıktan sonra üstteki **Rehber** düğmesiyle 5 adımlı turu açın; İleri/Geri ile gezinin. |
| Bir düğmenin ne yaptığını bilmiyorum | Akıllı Panel'deki *"Nasıl kullanılır?"* ve Ayarlar'daki *"Nereye ne yazmalı?"* popup'larına tıklayın; her adımın yanında açıklama var. |
| Diğer analiz sayfalarına nasıl ulaşırım? | Sol menüdeki butonlara tıklayın; 48 sayfanın tamamı açılır menü olmadan, her ekran genişliğinde doğrudan görünür. |
| Teknik terimleri anlamıyorum | Akıllı Panel'in en altındaki **"Teknik terimler sade dille"** bölümüne bakın; RSI'dan Monte Carlo'ya 20 terim günlük dille açıklanır. |
| R çarpanı nedir? | Kâr/zararın alınan riske (stop mesafesine) oranı. Detaylı anlatım **Sinyal performansı** sayfasındaki "R çarpanı nasıl hesaplanıyor?" bölümünde. |
| Sonuç defteri nerede saklanıyor? | `users/<kullanici>/performance.jsonl`. Hesabı silince veya veriler sıfırlanınca kaldırılır. |
| Şifremi unuttum | Yerel hesap sistemi olduğu için e-posta ile sıfırlama yok; hatırladığınız bir şifreyle kayıt olun. |
| Verilerimi sıfırlamak | **Hesabım → Verilerimi sıfırla** ayar/portföy/geçmişi temizler; **Hesabı sil** tüm hesabı kaldırır. |

## Yapı

```
borsa_bot/     # Sinyal, gösterge, backtest, veri, koruma motoru
ui/            # Streamlit katmanı: güven kapısı, denetim kaydı, hareket sistemi, akıllı rehber, sade dil sözlüğü, ajan, terminal, intraday, risk, performans defteri, doğrulama
app_pages/     # 48 sayfa (Akıllı Panel + 44 analiz/denetim aracı)
docs/          # Denetim raporu, araç planı, anahtar döndürme politikası, görseller
tests/         # Kontrat, golden fixture, invarians ve AppTest testleri
.github/       # CI workflow
assets/        # Logo
```

## Test ve doğrulama

- `python -m compileall` ile tüm modüller derlenir
- `tests/run_all.py`: veri şeması kontratları, golden fixture regresyonu, OHLC/fiyat invariansları, güven kapısı, fiyat alarmı ve takip stop (test sayısı sabit tutulmaz; çıktıyı okuyun)
- `tests/test_app_flow.py`: AppTest ile giriş + 48 sayfa + etkileşimler
- `.github/workflows/ci.yml`: her push'ta derleme + import çözümlemesi + testler + **48 sayfanın tamamı AppTest** + geniş gizli anahtar taraması
- Günlük kayıtlar `ui/log_store.py` ile temizlenir, kilitlenir ve 2 MB'ı geçince döndürülür (3 yedek)
- 2FA/TOTP (varsayılan kapalı): `ui/totp_2fa.py`; aynı kod 30 sn içinde ikinci kez kabul edilmez, sır şifreli saklanır. Açmak kullanıcı kararıdır (`docs/KARAR_BEKLEYENLER.md`)
- Anahtar döndürme politikası: `docs/SECRET_ROTATION.md` · Denetim sayfasında takip
- Kaynak doğrulama: resmi ücretsiz API olmayan VBTS/KAP/temettü için elle attestation (Denetim sayfası)
- Erişilebilirlik: tüm grafik/tablo çağrılarında `alt=` metni, KPI satırlarında `wrap=True`, `:focus-visible` ring, `prefers-reduced-motion` desteği
- Denetim raporu: `docs/AUDIT_REPORT.md`
- Gerçek para geçişi için gereksinimler ve eksiklik analizi: `docs/GERCEK_PARA_YOL_HARITASI.md` (uygulama **paper-only** ve gerçek para için **onaylanmamıştır**)
- **Strateji doğrulama sonucu:** `docs/STRATEJI_ARASTIRMA_SONUCU.md` — 7 gerçek çift, 228 kombinasyon, komisyon sonrası **0 pozitif expectancy**; mevcut sinyal ailesi kârlı değildir, canlı işlem durdurulmuştur. Yatırma yapmadan önce okuyun.
- **Gerçek emir yolu MERKEZİ ve KANITA BAĞLI:** `ui/order_gate.py` tüm yazma/order isteklerini tek noktada kontrol eder. İki yetki yolu vardır: (1) insan çift kilidi (`security.allow_real_orders: true` **ve** `HSC_ALLOW_REAL_ORDERS=YES`) — artık gerekli değil; (2) `ui/otonom_yetki.py` makine kararı — kanıt dosyasının SHA256'sı, tazeliği, kod sürümü ve tüm eşikler geçtiğinde yetki kendiliğinden armar. `kill-switch` / `HALT` her iki yolu da her zaman geçersiz kılar. Eski `ui/live_guard.py`, `live_trading.enabled`, `HSC_LIVE_ARMED` kilitlemleri yalnızca hazırlık iskeletidir.
- **Borsa adaptörleri (salt okuma amaçlı):** `ui/exchange_probe.py` hangi borsa API'sinin erişilebilir olduğunu test eder; `ui/binance_tr_bot.py` Binance TR için gerçek fiyat/mum ve hesap (salt okuma) sorguları içerir. Fiyat verileri gerçek borsa verisidir, fakat **bu adaptörlerden çıkan hiçbir emir merkezi kapıyı aşamaz**. Ayrıntılar: `docs/GERCEK_PARA_YOL_HARITASI.md`. API anahtarını **sohbete değil** panelden veya `.streamlit/secrets.toml` içine yazın.

## Akıllı Üretim (2026-11-25)

Meta ile ortak, onaylı ve tek seferde düzeltme prensibiyle yapılan son iyileştirmeler:

- **Windows ↔ Android aynası:** `ui/mirror_sequence.py` komutları artık GERÇEK etki uygular; etki başarısızsa `done` yazılmaz (fail-closed, idempotent, `pending → seen → done`). `navigate` gerçek sayfa geçişi, `status_request` yanıt defteri, `pause_monitor` gerçek duraklatma, `focus_page` odaklama. Çevrimdışı kuyrukta komut kaybolmaz; yeniden bağlanınca tam bir kez uygulanır.
- **KÂR MERKEZİ kanıt bloğu:** `audit()` fonksiyonlarının düşürdüğü sözleşme alanları düzeltildi (`expected`, `projected_100_verify_min`, `after`, `cost_before_tl`, `before/after_controls`) ve eksik atama/importlar eklendi. Hata caption'ı artık gerçek tip/mesaj/satır gösterir; panel 90 → 141 caption olarak tam çiziliyor.
- **Yedekleme:** ANA PANEL'deki **Yedek Al** butonu gerçek `create_backup()` çağırır (SHA256 manifest); geri yükleme tatbikatında 4/4 dosya doğrulandı.
- **Ortam:** `requirements.lock.txt` — `pip freeze` ile 97 sabit sürüm (tekrar üretilebilir kurulum).
- **Alarm:** `ui/notify.py` içinde ağa çıkmayan `test alarm drill'i` — kanal hazırlığı + gizlilik kontrolü, append-only iz; gerçek bildirim gönderilmez.
- **Doğrulama kanıtı:** `pytest 2106 passed` · `run_all 70/70` · `dogrula.py 14/14 PASS` · 28 sayfa AppTest · `health ok` · replay parmak izi `cae56ff454e8`. Performans bütçesinde 7 kayıt / 0 aşım; gerçek verify 216–219 sn (300 sn bütçe).
- **Durum:** Değer/maliyet oranı 0.883 → 1.199, TCO ₺100.800 → ₺74.200. Bütün denetimler **NO-GO**; canlı işlem kapalı, gerçek emir YOK.

## ⚠️ Yasal uyarı

Bu proje **yatırım tavsiyesi vermez** ve **kâr garantisi etmez**. Gerçek emir, yalnızca sistemin kendi ölçtüğü kanıt geçtiğinde (insan onayı olmadan) gönderilir; şu an kanıt NO-GO olduğu için gerçek alım kapalıdır, kağıt simülasyon çalışır. Ücretsiz veri kaynakları **~15 dakika gecikmelidir**; gerçek zamanlı BIST verisi lisanslı veri sağlayıcı gerektirir. Geçmiş performans gelecek getiriyi garanti etmez. Denetim sayfasındaki kontrol listesi mevcut strateji için **"GERÇEK PARA İÇİN ONAYLANMADI"** sonucunu vermektedir.

## Lisans

MIT — detaylar için `LICENSE` dosyasına bakın.

## Kod imzalama (Windows)
Windows EXE sürümleri, açık kaynak projelere ücretsiz kod imzalama sağlayan
**SignPath Foundation** programı üzerinden imzalanır. İmzalı sürümler
[GitHub Releases](https://github.com/hakansazci01/hsc-borsa-analiz/releases) sayfasında yayınlanır.

Gizlilik politikası: https://hakansazci01.github.io/hsc-borsa-analiz/privacy_tr.html

## Son belgeler (2026-12-17, kalanlar turu)

- Yardım merkezi: panel "Yardım" sayfası (`ui/yardim_merkezi.py`, `app_pages/yardim.py`)
- Sürüm bilgisi kartı: `ui/surum_bilgisi.py` · Mobil sürüm kuralı: `docs/MOBIL_SURUM_KURALI.md`
- Aylık performans özeti: `ui/aylik_ozet.py` (salt okunur defter)
- Türkçe hata metinleri: `docs/TURKCE_METIN_DUZELTMELERI.md`
- Yol güvenliği denetimi: `docs/YOL_GUVENLIGI_DENETIMI.md` (`ui/yol_guvenligi.py`)
- Bağımlılık envanteri: `docs/BAGIMLILIK_ENVANTERI.md` (`scripts/bagimlilik_envanteri.py`)
- Oturum çerezi güvenliği: `ui/oturum_guvenligi.py` · API doğrulama: `ui/api_dogrulama.py`
- Güvenli yeniden başlatma izleme modu: `ui/izleme_modu.py` · Tam gün simülasyonu: `ui/gun_simulasyonu.py`
- Günlük rapor: `scripts/gunluk_rapor.py` · Geri yükleme doğrulama: `scripts/geri_yukleme_dogrula.py`
- Test kapsamı: `docs/TEST_KAPSAMI.md` · Ölü kod: `docs/OLU_KOD_RAPORU.md` · API: `docs/API_DOKUMANI.md`
- Durum ve kalanlar: `docs/otonom_kuyruk.md`
