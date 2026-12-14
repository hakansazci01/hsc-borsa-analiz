// Çalışma-zamanı çeviri katmanı (bağlam gerektirmeyen metinler için).
import 'package:flutter/widgets.dart';

//
// Neden: bazı çekirdek dosyalar BuildContext taşımaz (sabit listeler, servisler).
// Bu katman Türkçe metni ANAHTAR olarak kullanır; çeviri yoksa Türkçe aynen döner
// (davranış bozulmaz). Dil, MaterialApp.builder içinde bir kez ayarlanır.
//
// Güvenlik notu: NO-GO / gerçek emir metinleri makine çevirisine bırakılmaz;
// elle yazılıp gözden geçirilir.
class L {
  L._();

  static String _dil = 'tr';

  static String get dil => _dil;

  static void setLocale(Locale locale) {
    final kod = locale.languageCode;
    _dil = _haritalar.containsKey(kod) || kod == 'tr' ? kod : 'tr';
  }

  /// Türkçe metni etkin dile çevir; çeviri yoksa Türkçe döner.
  static String tr(String metin) => _haritalar[_dil]?[metin] ?? metin;

  static const Map<String, Map<String, String>> _haritalar = {
    'en': {
      'Bilgisayar açık ve backend çalışıyor mu? (görev çubuğunu kontrol edin)':
          'Is the computer on and the backend running? (check the taskbar)',
      'Telefon ve bilgisayar aynı Wi-Fi ağında mı?':
          'Are the phone and computer on the same Wi-Fi network?',
      'Windows Güvenlik Duvarı 8010 portuna izin veriyor mu?':
          'Does Windows Firewall allow port 8010?',
      'Ayar simgesinden PC IP adresini doğrulayın.':
          'Verify the PC IP address from the settings icon.',
      'Ağ değiştiyse (örn. 4G’ye geçtiyseniz) Wi-Fi’ye dönün.':
          'If the network changed (e.g. you switched to 4G), switch back to Wi-Fi.',
      'Bağlantı koptu. Türkçe çözüm adımları ve tek dokunuşla yeniden bağlanma düğmesi. Gerçek emir gönderilmez, NO-GO korunur.':
          'Connection lost. Solution steps and a one-tap reconnect button. No real order is sent; NO-GO is preserved.',
      'Bağlantı koptu — ne yapmalısınız?':
          'Connection lost — what should you do?',
      'Bekleyen komutlar kuyrukta güvenle saklanır; veri kaybı yok, gerçek emir YOK, NO-GO korunur.':
          'Pending commands are kept safely in the queue; no data loss, NO real order, NO-GO preserved.',
      'Tek dokunuşla yeniden bağlan': 'Reconnect with one tap',
      'Hedef': 'Target',
      'Tema': 'Theme',
      'Yazı boyutu': 'Text size',
      'Yardım': 'Help',
      'Ayarlar': 'Settings',
      'Kurulum Yükle': 'Install app',
      'SMS aç': 'Open SMS',
      'Bağlantı kopyala': 'Copy link',
      'Raporu kopyala': 'Copy report',
      'Hızlı eylemler': 'Quick actions',
    },
    'de': {
      'Bilgisayar açık ve backend çalışıyor mu? (görev çubuğunu kontrol edin)':
          'Ist der Computer an und läuft das Backend? (Taskleiste prüfen)',
      'Telefon ve bilgisayar aynı Wi-Fi ağında mı?':
          'Sind Telefon und Computer im selben WLAN?',
      'Windows Güvenlik Duvarı 8010 portuna izin veriyor mu?':
          'Erlaubt die Windows-Firewall Port 8010?',
      'Ayar simgesinden PC IP adresini doğrulayın.':
          'Prüfe die PC-IP-Adresse über das Einstellungssymbol.',
      'Ağ değiştiyse (örn. 4G’ye geçtiyseniz) Wi-Fi’ye dönün.':
          'Wenn sich das Netz geändert hat (z. B. Wechsel zu 4G), zurück zu WLAN.',
      'Bağlantı koptu. Türkçe çözüm adımları ve tek dokunuşla yeniden bağlanma düğmesi. Gerçek emir gönderilmez, NO-GO korunur.':
          'Verbindung verloren. Lösungsschritte und Ein-Klick-Wiederverbindung. Es wird keine echte Order gesendet; NO-GO bleibt bestehen.',
      'Bağlantı koptu — ne yapmalısınız?':
          'Verbindung verloren — was tun?',
      'Bekleyen komutlar kuyrukta güvenle saklanır; veri kaybı yok, gerçek emir YOK, NO-GO korunur.':
          'Wartende Befehle werden sicher in der Warteschlange gehalten; kein Datenverlust, KEINE echte Order, NO-GO bleibt bestehen.',
      'Tek dokunuşla yeniden bağlan': 'Mit einem Tippen neu verbinden',
      'Hedef': 'Ziel',
      'Tema': 'Design',
      'Yazı boyutu': 'Schriftgröße',
      'Yardım': 'Hilfe',
      'Ayarlar': 'Einstellungen',
      'Kurulum Yükle': 'App installieren',
      'SMS aç': 'SMS öffnen',
      'Bağlantı kopyala': 'Link kopieren',
      'Raporu kopyala': 'Bericht kopieren',
      'Hızlı eylemler': 'Schnellaktionen',
    },
    'ar': {
      'Bilgisayar açık ve backend çalışıyor mu? (görev çubuğunu kontrol edin)':
          'هل الكمبيوتر قيد التشغيل والخادم يعمل؟ (تحقق من شريط المهام)',
      'Telefon ve bilgisayar aynı Wi-Fi ağında mı?':
          'هل الهاتف والكمبيوتر على نفس شبكة Wi-Fi؟',
      'Windows Güvenlik Duvarı 8010 portuna izin veriyor mu?':
          'هل يسمح جدار حماية Windows بالمنفذ 8010؟',
      'Ayar simgesinden PC IP adresini doğrulayın.':
          'تحقق من عنوان IP للكمبيوتر من أيقونة الإعدادات.',
      'Ağ değiştiyse (örn. 4G’ye geçtiyseniz) Wi-Fi’ye dönün.':
          'إذا تغيرت الشبكة (مثلاً انتقلت إلى 4G) فعُد إلى Wi-Fi.',
      'Bağlantı koptu. Türkçe çözüm adımları ve tek dokunuşla yeniden bağlanma düğmesi. Gerçek emir gönderilmez, NO-GO korunur.':
          'انقطع الاتصال. خطوات الحل وزر إعادة الاتصال بلمسة واحدة. لا يُرسَل أي أمر حقيقي، ويبقى NO-GO محفوظاً.',
      'Bağlantı koptu — ne yapmalısınız?':
          'انقطع الاتصال — ماذا تفعل؟',
      'Bekleyen komutlar kuyrukta güvenle saklanır; veri kaybı yok, gerçek emir YOK, NO-GO korunur.':
          'تُحفظ الأوامر المعلقة بأمان في قائمة الانتظار؛ لا فقدان للبيانات، ولا أوامر حقيقية، ويبقى NO-GO محفوظاً.',
      'Tek dokunuşla yeniden bağlan': 'إعادة الاتصال بلمسة واحدة',
      'Hedef': 'الهدف',
      'Tema': 'المظهر',
      'Yazı boyutu': 'حجم الخط',
      'Yardım': 'مساعدة',
      'Ayarlar': 'الإعدادات',
      'Kurulum Yükle': 'تثبيت التطبيق',
      'SMS aç': 'فتح الرسائل',
      'Bağlantı kopyala': 'نسخ الرابط',
      'Raporu kopyala': 'نسخ التقرير',
      'Hızlı eylemler': 'إجراءات سريعة',
    },
  };
}
