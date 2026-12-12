// ignore: unused_import
import 'package:intl/intl.dart' as intl;
import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Turkish (`tr`).
class AppLocalizationsTr extends AppLocalizations {
  AppLocalizationsTr([String locale = 'tr']) : super(locale);

  @override
  String get uygulamaAd => 'HSC Borsa Analiz';

  @override
  String panelGiris(String kullanici) {
    return 'Hoş geldin, $kullanici';
  }

  @override
  String get panelCikis => 'Çıkış';

  @override
  String get ortakEvet => 'Evet';

  @override
  String get ortakHayir => 'Hayır';

  @override
  String get ortakYukleniyor => 'Yükleniyor…';

  @override
  String get ortakHata => 'Hata';

  @override
  String get paraBakiye => 'Bakiye';

  @override
  String get paraKar => 'Kâr/Zarar';

  @override
  String get emirGercekKapali => 'Gerçek alım-satım emri gönderilmez (NO-GO)';

  @override
  String get dilSecim => 'Dil';
}
