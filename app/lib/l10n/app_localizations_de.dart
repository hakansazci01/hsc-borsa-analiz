// ignore: unused_import
import 'package:intl/intl.dart' as intl;
import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for German (`de`).
class AppLocalizationsDe extends AppLocalizations {
  AppLocalizationsDe([String locale = 'de']) : super(locale);

  @override
  String get uygulamaAd => 'HSC Borsa Analiz';

  @override
  String panelGiris(String kullanici) {
    return 'Willkommen, $kullanici';
  }

  @override
  String get panelCikis => 'Abmelden';

  @override
  String get ortakEvet => 'Ja';

  @override
  String get ortakHayir => 'Nein';

  @override
  String get ortakYukleniyor => 'Wird geladen…';

  @override
  String get ortakHata => 'Fehler';

  @override
  String get paraBakiye => 'Guthaben';

  @override
  String get paraKar => 'Gewinn/Verlust';

  @override
  String get emirGercekKapali => 'Echte Aufträge werden nie gesendet (NO-GO)';

  @override
  String get dilSecim => 'Sprache';
}
