# SENİN YAPMAN GEREKENLER — adım adım

> Bu liste yalnızca hesap, sertifika, hukuk ve onay gibi **dış işleri** içerir.
> Kod, test ve dokümantasyon tarafı otonom tamamlanır. Emir kapısı **NO-GO**
> kalır; bu adımların hiçbiri gerçek sermaye yetkisi vermez.

## 1) Google Play yayını (mobil mağaza)
1. https://play.google.com/console adresinde **geliştirici hesabı** aç (tek seferlik ücret).
2. **Gizlilik politikası URL'si** hazırla:
   - En kolay: backend'i tünelle yayınla ve `https://<tünel>/privacy` adresini kullan
     (sayfa zaten hazır: `/privacy?dil=tr` ve `?dil=en`).
   - Alternatif: `ui/yasal_sayfa.py` çıktısını statik bir HTML olarak GitHub Pages'e koy.
3. **Uygulama oluştur** → paket adı `com.example.hsc_borsa_analiz`.
4. **AAB yükle**: `app/build/app/outputs/bundle/release/app-release.aab` (hazır, imzalı).
5. **Mağaza listesi**: metinler `docs/MAGAZA_METINLERI.md` (tr/en/de/ar) · ekran görüntüleri
   (en az 2, 1080×2400 önerilir) · uygulama simgesi 512×512.
6. **Veri güvenliği formu** ve **içerik derecelendirmesi**: cevaplar `docs/MAGAZA_HAZIRLIK.md`.
7. Hedef kitle: 18+ · finans kategorisi beyanları.
8. Önce **kapalı test** → sonra üretim.

## 2) Windows EXE kod imzası
1. Bir **kod imzalama sertifikası** al (ör. SSL.com, Sectigo, veya Azure Trusted Signing).
2. Sertifikayı kur, `signtool sign /fd sha256 /tr http://timestamp.digicert.com /td sha256 /a dist_windows\HSC_Borsa_Analiz.exe` ile imzala.
3. İstersen bana sertifikanın yolunu söyle; build betiğine imza adımını ekleyeyim (anahtar bende saklanmaz).

## 3) Firewall sıkılaştırma (UAC)
- Yönetici PowerShell aç:
  `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\guvenlik_duvari.ps1`
- UAC isteminde **Evet**'e bas. (Bu adım otonom yapılamıyor: yükseltme onayı gerekiyor.)

## 4) İkinci borsa (canlı bağlantı)
1. Borsa seç: OKX / Kraken / Binance Global (herkese açık fiyat adapteri hazır).
2. Borsada **API anahtarı** oluştur; başlangıçta yalnızca **okuma** izni ver.
3. Panel → Ayarlar → API anahtarı alanına gir (yerel şifreli kasaya yazılır; repoya girmez).
4. Anahtarı bana asla mesajla gönderme; yalnızca paneldeki kasaya gir.

## 5) Hukuk incelemesi
1. `docs/YASAL_METINLER.md` ve `/privacy` `/terms` metinlerini bir hukukçuya incelet.
2. Şirket / veri sorumlusu bilgilerini ilet; `ui/yasal_sayfa.py` ve dokümana işleyeyim.
3. Ülke bazlı konum (MiCA/VASP) değerlendirmesi.

## 6) Keystore yedeği
- `C:\Users\hakan\HSC_YEDEK\release_keystore_yedek.zip` dosyasını **USB / başka cihaza** kopyala.
- Bu dosya kaybolursa Play Store'da uygulama güncellenemez.

## 7) İnsan çeviri incelemesi (opsiyonel)
- `locales/GLOSSARY.md` terim sözlüğüne göre `locales/en.json`, `de.json`, `ar.json` gözden geçir.
- Mobil ARB dosyaları: `app/lib/l10n/*.arb`.

## 8) Gerçek emir kapısı (bilinçli olarak sende)
- Kanıt eşikleri geçmeden (yeterli işlem sayısı, OOS pozitif, DSR/PBO) kapı açılmaz.
- Açılsa bile tek kullanımlık insan arm anahtarı gerekir. Bu adımı ben tek başıma yapmam.

## Otonom kalanlar (ben yaparım)
- Mobil arayüz metinlerinin tamamının çok dile taşınması (428 metin)
- Panel para/tarih biçimlerinin kalan kısmının locale'e bağlanması
- Çeviri kapsam testlerinin genişletilmesi ve dokümantasyon
