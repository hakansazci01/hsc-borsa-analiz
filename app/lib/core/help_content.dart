// Uygulama içi Türkçe yardım içeriği (Meta ::DEV37) — salt metin, emir YOK.
class HelpSection {
  final String title;
  final String body;

  /// ::DEV66 — boş değilse bu bölümde tek dokunuşla ayar dialogu açılır.
  final String action;

  const HelpSection(this.title, this.body, [this.action = '']);
}

const List<HelpSection> kHelpSections = [
  HelpSection(
      'Bu uygulama ne yapar?',
      'BTC_TRY ve ETH_TRY verilerini bilgisayarınızdan okur, maliyet SONRASI '
          'NET sonuçları, risk göstergelerini ve karar gerekçelerini gösterir. '
          'Gerçek alım-satım emri GÖNDERMEZ. paper_only=True, NO-GO.'),
  HelpSection(
      'Gireceğiniz tek veri nedir?',
      'Yalnızca bilgisayarın LAN IP adresi ve portu (örn. 192.168.1.42:8010). '
          'Ayar simgesinden girilir; ilk açılışta 3 adımlı sihirbaz sorar. '
          'Windows KÂR MERKEZİ\'ndeki HSC1-... kurulum kodu yapıştırılabilir — '
          'kamera izni gerekmez. Fiyat/bakiye/emir verisi girmezsiniz.'),
  HelpSection(
      'NO-GO ne demek?',
      'Hiçbir strateji maliyet sonrası NET>0, HODL üstünlüğü ve walk-forward/'
          'DSR/PBO eşiklerini aşmadı. Bu yüzden sistem GO vermez; öneriler '
          'yalnızca öneridir, ASLA otomatik uygulanmaz. 🚀 düğmesi sadece durum '
          'sorgular, AL/SAT emri değildir.'),
  HelpSection(
      'Ekranlardaki rozetlerin anlamı',
      'BAĞLI/KOPTU: bilgisayar bağlantısı. TAZE/BAYAT: fiyat verisinin yaşı '
          '(300 sn üstü bayat kanıtlar geçersiz). NO-GO + son NET: tek bakışta '
          'durum. Portföy: sembol bazlı NET. Risk: drawdown/volatilite/yoğunlaşma. '
          'Karar defteri: her red kararının gerekçesi ve kanıtı.'),
  HelpSection(
      'Bağlantı kurulamıyor',
      'Bilgisayar açık mı, backend 8010 portunda çalışıyor mu? Telefon ve PC '
          'aynı Wi-Fi\'de mi? Windows Güvenlik Duvarı TCP 8010 izinli mi? IP doğru '
          'mu (ipconfig → IPv4 Address)? "Yeniden dene"ye dokunun.'),
  HelpSection(
      'Veri BAYAT uyarısı',
      'Fiyat akışı 300 saniyeden uzun süre doğrulanmadı. Tüm kanıtlar geçersiz '
          'sayılır; karar vermek için bilgisayardaki veri akışını ve sağlık '
          'panelini kontrol edin.'),
  HelpSection(
      'Güvenlik ve gizlilik',
      'API anahtarı, şifre, hesap bilgisi istenmez. PC IP\'si yalnızca '
          'cihazınızda saklanır. Gerçek para hareketi, para çekme veya emir '
          'çağrısı yoktur. Denetim raporu Windows arayüzünden HTML olarak '
          'indirilebilir.'),
  // ::DEV66 — tek dokunuşla ayar kısayolları
  HelpSection(
      'Tema ayarı',
      'Açık, koyu veya otomatik tema. Koyu temada NO-GO kilidi yüksek '
          'kontrastta kalır. Değişiklik anında uygulanır.',
      'theme'),
  HelpSection(
      'Yazı boyutu',
      'Küçük / normal / büyük. Ekran okuyucu ve büyük yazı için; '
          'değişiklik anında uygulanır.',
      'text'),
  HelpSection(
      'Erişilebilirlik',
      'Semantics etiketleri, yazı ölçeği ve taşma koruması açıktır. '
          'Hızlı eylemler ve NO-GO rozeti ekran okuyucuda okunur.',
      'accessibility'),
  HelpSection(
      'Güvenlik bilgisi',
      'PAPER-ONLY: gerçek alım-satım emri GÖNDERİLMEZ. Tüm sonuçlar '
          'maliyet sonrası NET ve NO-GO kararıdır.',
      'safety'),
  HelpSection(
      'Dokunma hedefleri (::DEV67)',
      'Tüm butonlar en az 48dp dokunma alanı ve ekran okuyucu etiketi taşır. '
          'Büyük yazıda taşma testleri yapılır.',
      'touch'),
];
