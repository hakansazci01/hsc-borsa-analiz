# Mobil sürüm ve uyumluluk kuralı

- **Tek kaynak:** güncel sürüm `app/pubspec.yaml` `version:` satırıdır (ör. `1.0.1+2`).
  En düşük desteklenen sürüm `ui/mobil_surum.py` içindeki `MIN_DESTEKLENEN` sabitidir.
- **Uç:** `GET /app/version` sırsız yanıtta `version`, `min_supported`, `apk_url`,
  `apk_sha256`, `apk_size`, `ok`, `verdict=NO-GO`, `live_allowed=false` döndürür.
- **Uygulama:** Flutter açılışta ucu okur. Cihaz sürümü `min_supported` altındaysa
  Türkçe "Uygulamanın yeni sürümü gerekli" uyarısı gösterilir. Sunucuya ulaşılamazsa
  uyarı gösterilmez (sessiz geç).
- **Sürüm artırma:** Her APK yayınında `pubspec.yaml` `version` değerini artır
  (`+build` sayısı her yüklemede +1). Kırıcı değişiklikte (`min_supported` yükseltmek
  gerekiyorsa) önce `ui/mobil_surum.py` `MIN_DESTEKLENEN` değerini güncelle, ardından
  yeni APK'yı yayınla. Geri uyumlu değişiklikte `MIN_DESTEKLENEN` sabit kalır.
- **Sınır:** Bu bilgi yalnız uyarıdır; emir yetkisi vermez. Gerçek emir kapalıdır.
