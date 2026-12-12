// ignore: unused_import
import 'package:intl/intl.dart' as intl;
import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get uygulamaAd => 'HSC Borsa Analiz';

  @override
  String panelGiris(String kullanici) {
    return 'Welcome, $kullanici';
  }

  @override
  String get panelCikis => 'Sign out';

  @override
  String get ortakEvet => 'Yes';

  @override
  String get ortakHayir => 'No';

  @override
  String get ortakYukleniyor => 'Loading…';

  @override
  String get ortakHata => 'Error';

  @override
  String get paraBakiye => 'Balance';

  @override
  String get paraKar => 'Profit/Loss';

  @override
  String get emirGercekKapali => 'Real orders are never sent (NO-GO)';

  @override
  String get dilSecim => 'Language';
}
