# FCM PUSH BİLDİRİM KURULUMU

Mobil uygulama FCM'i **hazır ama yapılandırılmamış** olarak içerir: yapılandırma
yoksa bildirimler sessizce devre dışı kalır, uygulama normal açılır (fail-soft).

## Neden kullanıcı işlemi gerekiyor?
Firebase projesi ve buna ait `google-services.json` **hesap sahibinin**
Firebase konsolundan üretilir; kod bunu uyduramaz.

## Adımlar
1. https://console.firebase.google.com → yeni proje.
2. Projeye **Android uygulaması** ekle:
   - Paket adı: `com.example.hsc_borsa_analiz`
   - İsteğe bağlı takma ad: HSC Borsa Analiz
3. `google-services.json` dosyasını indir ve şuraya koy:
   `app/android/app/google-services.json`
4. Gradle eklentisini etkinleştir (dosya zaten varsa atla):
   - `app/android/settings.gradle.kts` → `plugins { ... id("com.google.gms.google-services") version "4.4.2" apply false }`
   - `app/android/app/build.gradle.kts` → `plugins { ... id("com.google.gms.google-services") }`
5. `flutter build apk --release` ve yeniden kur.

## Önemli sınır
Bu yapılandırma yalnızca cihazın **bildirim almasını** sağlar. Sunucudan push
**göndermek** için Firebase servis hesabı anahtarı (Admin SDK) gerekir; bu
anahtar repoya konmaz. O aşama yapılmadan uygulama kendi ürettiği yerel
bildirimleri gösterir.

## Şu an çalışan alternatif
Telegram canlı kontrolü (`/islem`, `/ozet`, `/kar`, `/pozisyon`, `/btc`, `/eth`)
push yapılandırması olmadan da telefondan çalışır.
