# Bağlantı Hata Analizi - Telefon Dışarıdayken

Amaç: kopma/gecikme/güven sorunlarında sistemin **yanlış işlem** üretmediğini
kanıtlamak ve her hata modunda ne olacağını önceden bilmek.

Genel ilke: sistem her belirsizlikte **fail-closed** davranır (işlem yapmamak
doğru davranıştır) ve gerçek emir kapısı NO-GO'dur.

## Hata modları ve kanıtlanmış davranış

| # | Hata modu | Ne olur | Koruma (kanıt) |
|---|---|---|---|
| 1 | USB kablosu çıktı / dışarı çıktın | Uygulama 127.0.0.1 köprüsüne ulaşamaz; veriler gelmez, ekranlar hata/boş gösterir | İstekler başarısız olur, hiçbir emir üretilmez; emir kapısı NO-GO |
| 2 | Wi-Fi / mobil veri koptu | Aynı: istekler zaman aşımına düşer | WS üstel geri çekilme (ws_client.dart:18 maxAttempts=8); HTTP hataları yakalanır |
| 3 | Tünel yeniden başladı (URL değişti) | Dış adres değişir; eski adres yanıt vermez | Uygulama yalnızca yapılandırılmış adrese gider; yanlış yere gitmez |
| 4 | Backend yeniden başladı | Kısa kesinti; oturumlar artık KALICI (SQLite) | users/hsc_backend.db kalıcı; yeniden bağlanınca token geçerli kalır |
| 5 | Oturum token'ı süresi doldu (24 saat) | Sunucu 401 döner; uygulama açılışta `verify()` ile doğrular ve giriş ekranına düşer | main.dart:1630; yanlış işlem yok, sadece yeniden giriş |
| 6 | Kopukken biriken komutlar | Kuyruktaki komutlar 120 san TTL ile tutulur; **bayat olan ASLA gönderilmez** | offline_queue.dart:4-8, 69-71; idempotent `client_order_id` (offline_queue.dart:50) |
| 7 | Aynı komut iki kez gönderildi | Sunucu idempotency anahtarıyla tekilleştirir | backend idempotency katmanı; queue `client_order_id` |
| 8 | Eski/eski görünen veri | Veri tazelik kontrolü: bayat veride kanıt geçersiz sayılır | data_freshness; panelde "veri BAYAT - NO-GO" uyarısı |
| 9 | Yanlış cihaz/hesap | Her kayıt kullanıcı adına bağlıdır; başka kullanıcının verisine erişim yok | watch_alerts IDOR testi; kullanıcı bazlı kuyruk |
| 10 | Saat farkı (cihaz saati değişti) | TTL hesabı cihaz saatine bağlıdır; saat ileri alınırsa komutlar gereğinden erken atılır (güvenli yön) | offline_queue.dart:53, 64-65 |
| 11 | Telefon uygulaması çöktü | Sunucudaki kâğıt motoru çalışmaya devam eder; gerçek emir çıkmaz | hsc-motor servisi kâğıt modda; emir kapısı NO-GO |
| 12 | Kötü niyetli ağ (halka açık Wi-Fi) | Tüm dış trafik HTTPS (TLS) ile şifrelidir; token başlığı düz gitmez | trycloudflare adresleri https; HostConfig https |
| 13 | Anahtar/token sızdı | Token 24 saatte dolara; yeniden girişte yenisi verilir | 24 saat TTL |

## Operasyon rehberi

- **Evde (USB bağlı)**: uygulama `127.0.0.1:18010` (API) ve `127.0.0.1:18501`
  (panel) adreslerini kullanır. PC kapalıysa bağlantı yoktur.
- **Dışarıda**: genel tünel adresi gerekir (örn.
  `hsc://borsa/connect?host=<tünel>&port=443&scheme=https&auto=true`).
  Tünel adresi değişirse bağlantı linki de yenilenmeli.
- **Her durumda**: bağlantı yoksa sistem işlem YAPMAZ. Emir üretmek için
  bağlantı şarttır ve gerçek emir için ayrıca NO-GO kapısı vardır.

## Kalan boşluklar (bilinçli)
1. Uygulama içi "çevrimdışı" rozeti görsel doğrulaması yapılmadı (telefon ekranı
   bu oturumda yakalanamıyor).
2. Tünel adresi sabit değil; alan adı + named tunnel ile kalıcı adres
   yapılabilir (plana dahil).
3. Hücresel veride uzun süre kopmada uygulama sekmelerini yeniden yüklemek
   gerekebilir (Streamlit oturumu düşebilir) - veri kaybı yoktur, sadece ekran
   yenilenir.
