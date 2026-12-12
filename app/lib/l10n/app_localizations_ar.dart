// ignore: unused_import
import 'package:intl/intl.dart' as intl;
import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Arabic (`ar`).
class AppLocalizationsAr extends AppLocalizations {
  AppLocalizationsAr([String locale = 'ar']) : super(locale);

  @override
  String get uygulamaAd => 'HSC Borsa Analiz';

  @override
  String panelGiris(String kullanici) {
    return 'مرحبًا، $kullanici';
  }

  @override
  String get panelCikis => 'تسجيل الخروج';

  @override
  String get ortakEvet => 'نعم';

  @override
  String get ortakHayir => 'لا';

  @override
  String get ortakYukleniyor => 'جارٍ التحميل…';

  @override
  String get ortakHata => 'خطأ';

  @override
  String get paraBakiye => 'الرصيد';

  @override
  String get paraKar => 'الربح/الخسارة';

  @override
  String get emirGercekKapali => 'لا يتم إرسال أوامر حقيقية (NO-GO)';

  @override
  String get dilSecim => 'اللغة';
}
