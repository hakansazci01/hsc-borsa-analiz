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
      'son doğrulanan': 'last verified',
      'VERİ BAYAT': 'DATA STALE',
      'BAĞLI': 'CONNECTED',
      'KOPTU': 'DISCONNECTED',
      'YENİDEN_DENENİYOR': 'RECONNECTING',
      'son senkron': 'last sync',
      'EMİR YOK': 'NO ORDERS',
      'PAPER-ONLY · GERÇEK EMİR YOK · NO-GO':
          'PAPER-ONLY · NO REAL ORDERS · NO-GO',
      'PAPER-ONLY · GERÇEK ALIM-SATIM EMRİ GÖNDERİLMEZ · NO-GO':
          'PAPER-ONLY · NO REAL BUY/SELL ORDER IS SENT · NO-GO',
      'Güvenlik: PAPER-ONLY. Gerçek alım satım emri GÖNDERİLMEZ. Tüm sonuçlar maliyet sonrası NET ve NO-GO kararıdır.':
          'Safety: PAPER-ONLY. No real buy/sell order is SENT. All results are NET after cost and a NO-GO decision.',
      'Canlı aktivite': 'Live activity',
      'Gerçek alım satım emri gönderilmez.':
          'No real buy/sell order is sent.',
      'Durum sorgula': 'Query status',
      'Backend sağlık ve son seq durumunu sorar; yan etki YOK.':
          'Asks the backend health and last seq status; NO side effects.',
      'Sayfa odağı': 'Focus page',
      'Hedef cihazda ilgili paneli öne getirir; emir değildir.':
          'Brings the panel to the front on the target device; it is not an order.',
      'İzlemeyi duraklat': 'Pause monitoring',
      'Sinyal izlemeyi geçici duraklatır; canlı emir açmaz.':
          'Temporarily pauses signal monitoring; it does not open live orders.',
      'Geri (Bar)': 'Back (bar)',
      'İleri (Bar)': 'Forward (bar)',
      'Duraklat': 'Pause',
      'Devam Et': 'Resume',
      'Durdur': 'Stop',
      'Başlat': 'Start',
      'Replay verisi yok': 'No replay data',
      '1) Aşağıdaki SMS metnini telefonunuza gönderin (veya SMS uygulamasında aç)':
          '1) Send the SMS text below to your phone (or open it in the SMS app)',
      "2) Telefonda bağlantıyı açın ve APK'yı indirin":
          '2) Open the link on the phone and download the APK',
      '3) Android "Bilinmeyen kaynaklardan yükleme" onayını verin':
          '3) Approve "Install from unknown sources" on Android',
      '4) Uygulamayı açıp ilk açılışta PC IP adresini girin':
          '4) Open the app and enter the PC IP address on first launch',
      'Sıradaki adımlar': 'Next steps',
      'Gönderilecek SMS': 'SMS to send',
      'Son kurulum onayı sizde · gerçek emir YOK · NO-GO':
          'Final install approval is yours · NO real orders · NO-GO',
      'N/A · veri yok': 'N/A · no data',
      'TAZE': 'FRESH',
      'dk önce': 'min ago',
      'GECİKMELİ': 'DELAYED',
      'dk': 'min',
      'BAYAT': 'STALE',
      'karar verilmez': 'no decision',
      'KOPTU — salt okunur': 'DISCONNECTED — read-only',
      'Yeni Strateji': 'New Strategy',
      'Strateji Oluşturucu': 'Strategy Builder',
      'Kaydet': 'Save',
      'Kod Oluştur': 'Generate Code',
      'Backtest Çalıştır': 'Run Backtest',
      'Giriş': 'Entry',
      'Çıkış': 'Exit',
      'Filtre': 'Filter',
      'Risk': 'Risk',
      'Bloklar': 'Blocks',
      'Sil': 'Delete',
      'Kopyala': 'Copy',
      'Parametreler': 'Parameters',
      'Hızlı': 'Fast',
      'Yavaş': 'Slow',
      'Hızlı EMA': 'Fast EMA',
      'Yavaş EMA': 'Slow EMA',
      'Seviye': 'Level',
      'Yüzde %': 'Percent %',
      'Koşul': 'Condition',
      'Strateji kaydedildi': 'Strategy saved',
      'Kapat': 'Close',
      'Backtest başlatıldı...': 'Backtest started...',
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
      'son doğrulanan': 'zuletzt bestätigt',
      'VERİ BAYAT': 'DATEN VERALTET',
      'BAĞLI': 'VERBUNDEN',
      'KOPTU': 'GETRENNT',
      'YENİDEN_DENENİYOR': 'VERBINDUNG NEU',
      'son senkron': 'letzte Synchronisierung',
      'EMİR YOK': 'KEINE ORDERS',
      'PAPER-ONLY · GERÇEK EMİR YOK · NO-GO':
          'PAPER-ONLY · KEINE ECHTEN ORDERS · NO-GO',
      'PAPER-ONLY · GERÇEK ALIM-SATIM EMRİ GÖNDERİLMEZ · NO-GO':
          'PAPER-ONLY · ES WIRD KEINE ECHTE KAUF-/VERKAUFSORDER GESENDET · NO-GO',
      'Güvenlik: PAPER-ONLY. Gerçek alım satım emri GÖNDERİLMEZ. Tüm sonuçlar maliyet sonrası NET ve NO-GO kararıdır.':
          'Sicherheit: PAPER-ONLY. Es wird keine echte Kauf-/Verkaufsorder GESENDET. Alle Ergebnisse sind NETTO nach Kosten und eine NO-GO-Entscheidung.',
      'Canlı aktivite': 'Live-Aktivität',
      'Gerçek alım satım emri gönderilmez.':
          'Es wird keine echte Kauf-/Verkaufsorder gesendet.',
      'Durum sorgula': 'Status abfragen',
      'Backend sağlık ve son seq durumunu sorar; yan etki YOK.':
          'Fragt Backend-Zustand und letzte Seq ab; KEINE Nebenwirkungen.',
      'Sayfa odağı': 'Seite fokussieren',
      'Hedef cihazda ilgili paneli öne getirir; emir değildir.':
          'Bringt das Panel auf dem Zielgerät nach vorne; keine Order.',
      'İzlemeyi duraklat': 'Überwachung pausieren',
      'Sinyal izlemeyi geçici duraklatır; canlı emir açmaz.':
          'Pausiert die Signalüberwachung vorübergehend; öffnet keine echten Orders.',
      'Geri (Bar)': 'Zurück (Bar)',
      'İleri (Bar)': 'Vor (Bar)',
      'Duraklat': 'Pausieren',
      'Devam Et': 'Fortsetzen',
      'Durdur': 'Stoppen',
      'Başlat': 'Starten',
      'Replay verisi yok': 'Keine Replay-Daten',
      '1) Aşağıdaki SMS metnini telefonunuza gönderin (veya SMS uygulamasında aç)':
          '1) Sende den folgenden SMS-Text an dein Telefon (oder öffne ihn in der SMS-App)',
      "2) Telefonda bağlantıyı açın ve APK'yı indirin":
          '2) Öffne den Link auf dem Telefon und lade die APK herunter',
      '3) Android "Bilinmeyen kaynaklardan yükleme" onayını verin':
          '3) Bestätige auf Android "Installation aus unbekannten Quellen"',
      '4) Uygulamayı açıp ilk açılışta PC IP adresini girin':
          '4) Öffne die App und gib beim ersten Start die PC-IP-Adresse ein',
      'Sıradaki adımlar': 'Nächste Schritte',
      'Gönderilecek SMS': 'Zu sendende SMS',
      'Son kurulum onayı sizde · gerçek emir YOK · NO-GO':
          'Letzte Installationsbestätigung liegt bei dir · KEINE echten Orders · NO-GO',
      'N/A · veri yok': 'N/A · keine Daten',
      'TAZE': 'FRISCH',
      'dk önce': 'Min. zuvor',
      'GECİKMELİ': 'VERZÖGERT',
      'dk': 'Min.',
      'BAYAT': 'VERALTET',
      'karar verilmez': 'keine Entscheidung',
      'KOPTU — salt okunur': 'GETRENNT — schreibgeschützt',
      'Yeni Strateji': 'Neue Strategie',
      'Strateji Oluşturucu': 'Strategie-Builder',
      'Kaydet': 'Speichern',
      'Kod Oluştur': 'Code erzeugen',
      'Backtest Çalıştır': 'Backtest starten',
      'Giriş': 'Einstieg',
      'Çıkış': 'Ausstieg',
      'Filtre': 'Filter',
      'Risk': 'Risiko',
      'Bloklar': 'Bausteine',
      'Sil': 'Löschen',
      'Kopyala': 'Kopieren',
      'Parametreler': 'Parameter',
      'Hızlı': 'Schnell',
      'Yavaş': 'Langsam',
      'Hızlı EMA': 'Schnelle EMA',
      'Yavaş EMA': 'Langsame EMA',
      'Seviye': 'Niveau',
      'Yüzde %': 'Prozent %',
      'Koşul': 'Bedingung',
      'Strateji kaydedildi': 'Strategie gespeichert',
      'Kapat': 'Schließen',
      'Backtest başlatıldı...': 'Backtest gestartet...',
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
      'son doğrulanan': 'آخر تحقق',
      'VERİ BAYAT': 'البيانات قديمة',
      'BAĞLI': 'متصل',
      'KOPTU': 'انقطع',
      'YENİDEN_DENENİYOR': 'إعادة المحاولة',
      'son senkron': 'آخر مزامنة',
      'EMİR YOK': 'لا أوامر',
      'PAPER-ONLY · GERÇEK EMİR YOK · NO-GO':
          'PAPER-ONLY · لا أوامر حقيقية · NO-GO',
      'PAPER-ONLY · GERÇEK ALIM-SATIM EMRİ GÖNDERİLMEZ · NO-GO':
          'PAPER-ONLY · لا يتم إرسال أوامر شراء/بيع حقيقية · NO-GO',
      'Güvenlik: PAPER-ONLY. Gerçek alım satım emri GÖNDERİLMEZ. Tüm sonuçlar maliyet sonrası NET ve NO-GO kararıdır.':
          'الأمان: PAPER-ONLY. لا يتم إرسال أي أمر شراء أو بيع حقيقي. جميع النتائج صافية بعد التكلفة وقرار NO-GO.',
      'Canlı aktivite': 'النشاط المباشر',
      'Gerçek alım satım emri gönderilmez.':
          'لا يتم إرسال أي أمر شراء أو بيع حقيقي.',
      'Durum sorgula': 'استعلام الحالة',
      'Backend sağlık ve son seq durumunu sorar; yan etki YOK.':
          'يستعلم عن صحة الخادم وآخر حالة seq؛ لا آثار جانبية.',
      'Sayfa odağı': 'تركيز الصفحة',
      'Hedef cihazda ilgili paneli öne getirir; emir değildir.':
          'يجلب اللوحة إلى المقدمة على الجهاز المستهدف؛ ليس أمراً.',
      'İzlemeyi duraklat': 'إيقاف المراقبة مؤقتاً',
      'Sinyal izlemeyi geçici duraklatır; canlı emir açmaz.':
          'يوقف مراقبة الإشارات مؤقتاً؛ لا يفتح أوامر حقيقية.',
      'Geri (Bar)': 'رجوع (شريط)',
      'İleri (Bar)': 'تقدم (شريط)',
      'Duraklat': 'إيقاف مؤقت',
      'Devam Et': 'استئناف',
      'Durdur': 'إيقاف',
      'Başlat': 'بدء',
      'Replay verisi yok': 'لا توجد بيانات إعادة',
      '1) Aşağıdaki SMS metnini telefonunuza gönderin (veya SMS uygulamasında aç)':
          '1) أرسل نص الرسالة أدناه إلى هاتفك (أو افتحه في تطبيق الرسائل)',
      "2) Telefonda bağlantıyı açın ve APK'yı indirin":
          '2) افتح الرابط على الهاتف ونزّل ملف APK',
      '3) Android "Bilinmeyen kaynaklardan yükleme" onayını verin':
          '3) وافق على "التثبيت من مصادر غير معروفة" في Android',
      '4) Uygulamayı açıp ilk açılışta PC IP adresini girin':
          '4) افتح التطبيق وأدخل عنوان IP للكمبيوتر عند أول تشغيل',
      'Sıradaki adımlar': 'الخطوات التالية',
      'Gönderilecek SMS': 'الرسالة المراد إرسالها',
      'Son kurulum onayı sizde · gerçek emir YOK · NO-GO':
          'الموافقة النهائية على التثبيت لديك · لا أوامر حقيقية · NO-GO',
      'N/A · veri yok': 'N/A · لا بيانات',
      'TAZE': 'حديث',
      'dk önce': 'دقيقة مضت',
      'GECİKMELİ': 'متأخر',
      'dk': 'دقيقة',
      'BAYAT': 'قديم',
      'karar verilmez': 'لا قرار',
      'KOPTU — salt okunur': 'انقطع — للقراءة فقط',
      'Yeni Strateji': 'استراتيجية جديدة',
      'Strateji Oluşturucu': 'منشئ الاستراتيجية',
      'Kaydet': 'حفظ',
      'Kod Oluştur': 'إنشاء الكود',
      'Backtest Çalıştır': 'تشغيل الاختبار',
      'Giriş': 'الدخول',
      'Çıkış': 'الخروج',
      'Filtre': 'فلتر',
      'Risk': 'المخاطر',
      'Bloklar': 'الكتل',
      'Sil': 'حذف',
      'Kopyala': 'نسخ',
      'Parametreler': 'المعاملات',
      'Hızlı': 'سريع',
      'Yavaş': 'بطيء',
      'Hızlı EMA': 'EMA سريع',
      'Yavaş EMA': 'EMA بطيء',
      'Seviye': 'المستوى',
      'Yüzde %': 'النسبة %',
      'Koşul': 'الشرط',
      'Strateji kaydedildi': 'تم حفظ الاستراتيجية',
      'Kapat': 'إغلاق',
      'Backtest başlatıldı...': 'بدأ الاختبار...',
    },
  };
}
