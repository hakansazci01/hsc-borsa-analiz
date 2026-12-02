# OTONOM ÇALIŞMA KILAVUZU — SİZ YOKKEN SİSTEM NE YAPAR?

Bu kılavuz şu soruyu yanıtlar: "Masaüstündeki kısa yola tıklayıp uygulamayı
başlattım. Ben uğraşmıyorken sistem gerçekten çalışıyor mu? İşlemleri nasıl
takip eder, kararı nasıl veririm?"

Kısaca: **başlatma, izleme ve kurgusal işlem tamamen otomatiktir. Yapay
zekâ yardımcısının (benim) ayakta olmam gerekmez.** Ben geliştirme, denetim
ve kanıt değerlendirmesi yaparım; sistemin günlük çalışması bana bağlı değildir.

---

## 1. Bilgisayar açıldığında ne olur?

1. Windows, `Startup\HSC_Bot_Start.bat` dosyasını çalıştırır.
2. Bu dosya projenin tek otoriter başlatıcısı olan `launch_all.py`'ı çağırır.
3. Başlatıcı önce eski kopyaları kapatır, kurtarma kontrolü yapar ve emir
   kapısının kapalı olduğunu loglar.
4. Ardından **5 arka plan süreci** başlatır:

| Süreç | Görevi |
|---|---|
| Gözetleyici (`watchdog_runner`) | Diğer süreçlerin sağlığını kontrol eder |
| İşlem motoru (`tr_runner`) | Analiz çevrimlerini çalıştırır |
| Zamanlayıcı (`autonomous_scheduler`) | Saatlik/günlük/haftalık görevleri yapar |
| Yönetici (`autonomous`) | Karar analizi yapar, gerekiyorsa motoru yönetir |
| Kağıt olasılık motoru (`olasilik_motor`) | Gerçek fiyatları izler, parçalı kurgusal pozisyon açar/kapatır |

5. Arayüz (Streamlit) `127.0.0.1:8501` adresinde açılır.

Masaüstündeki tek EXE'ye tıklamak da aynı arayüzü açar; arka plandaki
süreçler zaten ayakta ise yeniden başlatılmaz.

**Bekçi mekanizması:** `HSC_KeepAlive` zamanlanmış görevi **her 5 dakikada**
çalışır. Beş sürecin ve arayüzün sağlığını kontrol eder; biri durmuşsa
yeniden başlatır. Arayüz için `127.0.0.1:8501/_stcore/health` yanıtı
"200 ok" değilse otomatik ayağa kaldırılır. Yani siz hiçbir şey yapmasanız
da sistem kendini onarır.

---

## 2. Siz neyi ayarlarsınız?

- **Ayarlar** sayfası: izleme listesi, veri periyodu, risk profili
  (Temkinli / Dengeli / Atak), sinyal eşikleri, gösterge ağırlıkları,
  pozisyon büyüklüğü, stop/hedef, günlük zarar limiti ve bildirimler.
  Kaydedilen ayarlar kullanıcı dosyanıza yazılır; sonraki açılışta geri gelir.
- **Olasılık Portföyü** sayfası: olasılık özelliğini aç/kapat, yöntemi
  seç (Parçalı rotasyon / Yükselişte tut), risk düzeyini belir ve kaydet.
  Kayıtlı kullanıcıda bu ayar arka plandaki kağıt motora da geçer.
  Misafir oturumunda ayar yalnızca o oturum için geçerlidir.
- **Canlı işlem** sayfasındaki "strateji" ve "oturumu gerçek emir için
  onaylıyorum" kontrolleri oturuma özgüdür; gerçek emir kapısını açmaz.

Giriş yapmak zorunda değilsiniz: **"Misafir olarak devam"** ile tüm analiz
ve kurgusal işlem akışı kullanılabilir; yalnızca ayarlar kalıcı olmaz.

---

## 3. Siz yokken işlemler nasıl yapılır?

Kağıt olasılık motoru 5 dakikada bir tur atar (gerçek fiyatlar salt okunur
okunur):

1. BTC, ETH, SOL, XRP ve BNB için son fiyatları ve olasılıkları hesaplar.
2. Olasılığı en yüksek coinlere **parçalı kurgusal alış** açar (Atak ayarında
   5 parça).
3. Fiyat yükselirken pozisyonu **tutmazsanız kârı erken kesersiniz**; bu
   yüzden yükselişte müdahale edilmez, ATR izleyen stop kullanılır.
4. Düşüş öngörüsü oluşursa, stop kırılırsa veya **2 saatlik bekleme sınırı**
   dolarsa pozisyon kapanır.
5. Her alış ve satış, **maliyet sonrası net** sonuçla zincir-hash'li deftere
   yazılır. İşlem olmasa da her tur "kalp atışı" kaydı düşer.

Önemli: bu işlemlerin **tamamı kurgusaldır**. Hiçbir borsaya emir, çekme
veya transfer gönderilmez.

---

## 4. Çalıştığını nereden anlarsınız?

| Yer | Ne gösterir? |
|---|---|
| **BOT DURUMU** sayfası | Gözetleyici / motor / zamanlayıcı / yönetici için "ÇALIŞIYOR ♻️", son ve sonraki çevrim zamanı, kill-switch, emir kapısı (PAPER-ONLY 🔒), canlı bakiye, açık pozisyon, günlük net K/Z |
| **Olasılık Portföyü** | "Canlı kurgusal motor" kartı: Motor AÇIK/KAPALI, açık parça sayısı, kümülatif net, kapanan işlem ve açık coinler |
| **CANLI İŞLEM AKIŞI** | Ne alındı / ne satıldı, kâr-zarar, başarı oranları, işlem defteri (10 sn'de bir yenilenir) |
| **Sinyal performansı** | Kapanan kurgusal sinyallerin R çarpanı, kazanma oranı, net beklenti ve kümülatif eğri |
| **Paper Raporu (14 gün)** | Tamamlanmış kurgusal işlemler, net K/Z, rejim kapsamı ve GO/NO-GO gerekçeleri |
| `users\olasilik_motor.log` | Her turun kalp atışı ve al/sat kayıtları |
| `users\olasilik_motor_ledger.jsonl` | Zincir-hash'li, maliyet sonrası net işlem defteri |
| `users\keepalive.log` | Düşen süreçlerin/arayüzün ne zaman yeniden başlatıldığı |

Sistem durduysa ya da bir hata oluşsa bile ekranda **NO-GO / CANLI İŞLEM
KAPALI** ifadesi görünmeye devam eder — bu, güvenlik katmanının hâlâ
çalıştığını gösterir.

---

## 5. Kararı nasıl verirsiniz?

- Ekrandaki **NO-GO**, "şu anda gerçek para risksiz değil" demektir.
  Bu, sistemin çalışmadığı anlamına **gelmez**; kurgusal analiz ve işlemler
  devam eder.
- Gerçek paraya geçiş için gereken kanıt: maliyet sonrası tekrarlanan net
  kâr, **DSR ≥ 0,95**, **PBO < 0,1**, en az 30 kapanan işlem, farklı
  piyasa rejimlerinde aynı sonuç ve drawdown ≤ %20.
- Bu eşikler karşılanırsa geçiş **küçük bir sermaye dilimi ve sert zarar
  limitiyle** yapılır; tek seferde tüm bakiye açılmaz.
- Siz onay vermiş olsanız bile kanıt yokken gerçek emir açılmaz. Bu kural
  bakiyenizi korur.

---

## 6. Sık sorulan durumlar

**Bilgisayarı yeniden başlattım.** Startup kısa yolu her şeyi yeniden
başlatır; ayarlarınız ve kurgusal defteriniz korunur.

**Uygulama penceresini kapattım.** Arka plan süreçleri çalışmaya devam
eder; pencereyi tekrar açtığınızda aynı durumu görürsünüz.

**İnternet kesildi.** Fiyat okunamaz; motor hata kaydı düşer ve yeni işlem
açmaz (fail-closed). Bağlantı dönünce kaldığı yerden devam eder.

**Bir süreç düştü.** Bekçi 5 dakika içinde yeniden başlatır; `keepalive.log`
bun kaydeder.

**Yapay zekâ yardımcısı (ben) yokken çalışır mı?** Evet. Otonom çekirdek
bağımsızdır. Ben yalnızca yeni strateji geliştirir, hataları düzeltir ve
kanıt eşiklerini değerlendiririm.
