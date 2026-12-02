# Anahtar döndürme ve sır yönetimi politikası

Bu proje yerel, paper-only bir karar destek uygulamasıdır. Yine de API
anahtarları sızdığında kötüye kullanılabilir. Aşağıdaki kurallar geçerlidir.

## Saklama

- Gerçek anahtarlar **yalnızca** `.streamlit/secrets.toml` dosyasındadır ve
  `.gitignore` ile depo dışındadır. Depoda yalnızca `secrets.toml.example` bulunur.
- Anahtar değerleri arayüzde gösterilmez, günlüğe yazılmaz, denetim kaydına
  eklenmez. `ui/secret_policy.py` yalnızca **döndürme tarihlerini** tutar.
- **ONEDRIVE UYARISI (KRİTİK):** Bu proje şu anda
  `C:\Users\hakan\OneDrive\Desktop\al sat boto` altında, yani **OneDrive Desktop
  senkronizasyonunun içinde** bulunuyor. `secrets.toml` `.gitignore` ile depo
  dışında olsa bile OneDrive onu **buluta yükleyebilir, sürüm geçmişinde tutabilir
  ve diğer oturum açmış cihazlara kopyalayabilir**. "Silindi" sanılan bir anahtar
  sürüm geçmişinde yaşamaya devam eder. Bu yüzden:
  1. Projeyi **senkronize olmayan** bir dizine taşıyın (ör. `C:\Users\<kullanıcı>\Projects\al sat boto`) veya ilgili klasör için OneDrive senkronizasyonunu kapatın;
  2. OneDrive web arayüzünden **sürüm geçmişini** gözden geçirip eski sır dosyalarını kalıcı olarak kaldırın;
  3. Depoyu/yedekleri OneDrive altında tutmayın; gizli değerleri asla masaüstü kısayoluyla paylaşmayın.

## Döndürme sıklığı

| Servis | Süre | Not |
|---|---|---|
| Gemini API key | 90 gün | Google AI Studio'dan yenisi üretilir |
| Finnhub API key | 90 gün | Dashboard → API Key |
| Alpaca paper key/secret | 90 gün | Paper ortamı bile olsa döndürülür |
| Twilio auth token | 90 gün | Konsoldan rotate |
| SMTP uygulama şifresi | 90 gün | Google App Password |
| Inngest signing/event key | 90 gün | Environment ayarları |
| Telegram bot token | 90 gün | @BotFather `/revoke` |
| ntfy konusu | 180 gün | **Herkese açık** konu adı; tahmin edilemez olmalı, sızdıysa hemen yenilenir |

Şüpheli sızıntı durumunda **beklemeden** döndürün.

## ntfy konusu herkese açıktır — zorunlu kurallar

`ntfy.sh` üzerindeki bir konu **kimse tarafından, şifresiz abone edilebilir**;
konu adını bilen herkes mesajlarınızı okur. Konu bir sır değildir ama **erişim
kontrolü de değildir**. Bu yüzden:

- `config.yaml → alerts.ntfy_topic` için **uzun, rastgele ve tahmin edilemez** bir
  ad kullanın (ör. `hsc-<32+ rastgele karakter>`). Şu anki
  `borsa-hsc-tr-2026` gibi proje/adla yıl içeren tahmin edilebilir adlar **yetersizdir**;
  değiştirin.
- ntfy ile **asla** API anahtarı, secret, şifre, hesap numarası veya gerçek emir
  ayrıntısı göndermeyin. Bildirimler yalnızca karar değişimi/ durum bilgisidir.
- Bir konu adı geçmişte sohbette, ekran görüntüsünde veya depoda göründüyse
  **sızdı sayılır**: yeni bir konu adı üretip eskisini terk edin.
- Gerekiyorsa ntfy sunucusunu kendiniz barındırın veya erişim korumalı bir kanal
  kullanın; herkese açık konuyu "özel" sanmayın.

## Acil durum

1. Sağlayıcının panelinden anahtarı iptal et / revoke et.
2. Yeni anahtar üret ve `secrets.toml` içine yaz.
3. Uygulamayı yeniden başlat, "Denetim → Hızlı bağlantı testleri" ile doğrula.
4. `Denetim → Anahtar döndürme takibi` ekranından yeni tarihi kaydet.
5. OneDrive gibi bir senkronizasyon varsa sürüm geçmişini de gözden geçir.

## Denetim

`ui/secret_policy.py` 90 günü aşan anahtarları kırmızı, 14 gün içinde
dolacakları turuncu gösterir. "Kayıt yok" durumu **temiz** anlamına gelmez.
