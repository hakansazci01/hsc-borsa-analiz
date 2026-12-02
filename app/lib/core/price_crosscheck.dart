// Çapraz fiyat doğrulama (Meta ::DEV26) — salt okuma, NO-GO.
class PriceCrossCheck {
  static const double okPct = 0.5;
  static const double warnPct = 2.0;

  static String status(double? primary, double? secondary) {
    if (primary == null || secondary == null || primary <= 0) return 'VERI_YOK';
    final dev = (primary - secondary).abs() / primary * 100.0;
    if (dev < okPct) return 'OK';
    if (dev < warnPct) return 'UYARI';
    return 'SAPMA';
  }
}
