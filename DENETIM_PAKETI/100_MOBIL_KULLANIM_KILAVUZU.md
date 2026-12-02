# HSC Borsa Analiz — Telefon (Android) Kurulum ve Kullanım Kılavuzu

**ÖNEMLİ:** Bu uygulama **gerçek alım-satım emri göndermez**.
`paper_only=True`, `NO-GO`, `live_allowed=false`.
Sizin gireceğiniz tek veri **bilgisayarın IP adresidir**; alım-satım verisi
girmezsiniz, fiyat/analiz verisi bilgisayardan otomatik okunur.

---

## 1) APK'yı telefona kurun

1. `HSC_APP_PAKETI\Android\Flutter\HSC_Borsa_Analiz_Flutter.apk` dosyasını
   telefona aktarın (USB, e-posta, WhatsApp — fark etmez).
2. Dosyaya dokunun. Android "Bilinmeyen kaynaktan yükleme" izni isterse:
   **Ayarlar → Güvenlik → Bilinmeyen kaynaklar** → izin verip kurulumu tamamlayın.
3. Uygulamayı açın. **İlk açılışta 3 adımlı sihirbaz** karşılar:
   - **1/3 Güvenlik:** "Gerçek emir gönderilmez, paper-only, NO-GO" bilgisi.
   - **2/3 PC adresi:** IP:port girişi.
   - **3/3 Bağlantı testi:** test edip "Test et ve başlat" ile kurulum tamamlanır.
   Bu sihirbaz bir kez gösterilir; ayar simgesinden her zaman yeniden açılabilir.

## 2) Bilgisayarı hazırlayın

1. Bilgisayarda uygulamanın arka planı (backend) çalışıyor olmalı:
   ```
   cd "C:\Users\hakan\OneDrive\Desktop\al sat boto"
   .venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8010
   ```
   Bilgisayardaki Windows uygulaması (EXE) zaten bunu başlatır; ayrıca
   komut satırından başlatmanız gerekmez.
2. Telefon ve bilgisayar **aynı Wi-Fi** ağında olmalı.
3. Bilgisayarın LAN IP adresini öğrenin (Windows Komut İstemi):
   ```
   ipconfig
   ```
   "Wireless LAN adapter Wi-Fi" altındaki **IPv4 Address** değeri, örn. `192.168.1.42`.
4. Windows Güvenlik Duvarı 8010 portunu engelliyorsa izin verin:
   Gelen Kurallar → Yeni Kural → Port → TCP **8010** → Bağlantıya izin ver.

## 3) Uygulamaya IP adresini girin (TEK veri girişi burası)

1. Uygulamada sağ üstteki **ayar (dişli) simgesine** dokunun (veya ilk açılış
   sihirbazını izleyin).
2. **En kolayı — kurulum kodu:** Windows'ta **KÂR MERKEZİ** sayfasındaki
   `Telefon kurulum kodu: HSC1-...` satırını kopyalayıp telefona mesaj/e-posta
   ile gönderin; 2. adımdaki **"Kurulum kodunu yapıştır"** düğmesine dokunun.
   **Kamera izni gerekmez.**
   Elle yazmak isterseniz "PC IP:port" alanına bilgisayarın IP'sini yazın:
   ```
   192.168.1.42:8010
   ```
   - `http://` veya `ws://` öneklerini yazsanız da olur, uygulama temizler.
   - Port yazmazsanız **8010** varsayılan kabul edilir.
3. **"Bağlantıyı test et"** düğmesine dokunun. "Bağlantı OK" yazmalı.
   - Yazmazsa: IP yanlış, farklı Wi-Fi, veya Windows Güvenlik Duvarı 8010'i engelliyor.
4. **"Kaydet ve bağlan"** düğmesine dokunun. Uygulama yeniden başlar ve
   ayar telefon dá Kalıcı olarak saklanır; bir daha girmeniz gerekmez.

> Emülatör kullanıyorsanız adres `10.0.2.2:8010`'dur (varsayılan).

## 4) Neleri görürsünüz? (Hiçbir emir gönderilmez)

| Bölüm | Ne gösterir |
|---|---|
| Bağlantı rozeti | `BAĞLI` / `KOPTU` / `YENİDEN_DENENIYOR` + PC adresi |
| NO-GO kilit | Her zaman `CANLI İŞLEM KAPALI` — gerçek emir YOK |
| Sağlık | Veri tazeliği, gecikme, senkron, performans bütçesi |
| Portföy | BTC_TRY + ETH_TRY maliyet **sonrası** NET |
| Risk | Max drawdown, volatilite, yoğunlaşma |
| Karar defteri / rapor | Her NO-GO kararının gerekçesi ve kanıtı |
| Öneriler | Yalnızca öneri — **ASLA otomatik uygulanmaz** |

Komut düğmesi (🚀) yalnızca "durum sorgula" (**status_request**) gönderir;
**AL / SAT / emir** değildir. Kopukken komut kuyruğa yazılır, bağlanınca
gönderilir; TTL aşan bayat komutlar atılır.

## 5) Sık karşılaşılan sorunlar

| Belirti | Çözüm |
|---|---|
| "Bağlantı kurulamadı" | IP doğru mu? Aynı Wi-Fi? Windows 8010 portu açık mı? |
| `KOPTU` rozeti | Bilgisayar açık mı / backend çalışıyor mu? "Yeniden dene"ye basın |
| Veri gelmiyor ama bağlı | "Veri tazeliği BAYAT" uyarısı varsa bilgisayarda fiyat akışını kontrol edin |
| Uygulama açılmıyor | APK'yı kaldırıp yeniden kurun; Android sürümü güncel olsun |

## 6) Güvenlik notu

Uygulama **api key / secret istemez**, hesap bilgisi istemez, para hareketi yapmaz.
Girdiğiniz PC IP'si yalnızca cihazınızda saklanır. Tüm kanıtlar bilgisayardaki
`DENETIM_PAKETI.zip` ve `reports/` klasöründedir; dışarı aktarılabilir HTML
denetim raporu Windows arayüzündedir.

## 7) Kendini hazırla — kurulum köprüsü (`::DEV47`)

Ana ekrandaki **🚀 Kurulum köprüsü · kendini hazırla** kartındaki **Yükle**
düğmesiyle (Windows'ta KÂR MERKEZİ'ndeki aynı başlıklı bölümden):

1. Yönü seçin: **Windows → Telefon** (yeni APK kurulumu) veya
   **Telefon → Windows** (izinli cihaz komutları).
2. Android cep telefonu numaranızı girin ve **Bağlantı oluştur** deyin.
3. Otomatik hazırlanan **tek kullanımlık bağlantı** 10 dakika geçerlidir;
   **SMS uygulamasında aç** ile numaranıza gönderin.
   **SMS API anahtarı veya izni istenmez** — mesaj cihazınızın SMS uygulaması
   üzerinden gönderilir. Windows'ta bağlantıyı kopyalayıp mesajınıza yapıştırın,
   veya Windows'ta gösterilen **QR görselini** telefonunuzun kamera
   uygulamasıyla tarayın (bizim uygulamamızda kamera izni gerekmez).
   `HSC1-...` kurulum kodu için de ayrı bir QR gösterilir.
4. Telefonda bağlantıyı açın, APK'yı indirin. Android 8+ **Bilinmeyen
   kaynaklardan yükleme** onayını ister — bu onayı siz vermelisiniz; uygulama
   sessiz/kendiliğinden kurulum yapmaz.
5. Kurulumdan sonra ilk açılış sihirbazında PC IP adresini girin.

Bu akış **yalnızca kurulumu otomatik hazırlar**; SMS gönderme ve kurulum onayı
kullanıcıdadır. Gerçek alım-satım emri yoktur, `NO-GO` korunur.

---

*Bu kılavuz `::DEV33` ve `::DEV47` kapsamında Meta AI + Gemini ortak onayıyla hazırlanmıştır.*
