// Meta ::DEV26 — çapraz fiyat kontratı (salt okuma, NO-GO).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/price_crosscheck.dart';

void main() {
  test('sapma durumları + fail-closed', () {
    expect(PriceCrossCheck.status(100.0, 100.1), 'OK');
    expect(PriceCrossCheck.status(100.0, 101.0), 'UYARI');
    expect(PriceCrossCheck.status(100.0, 110.0), 'SAPMA');
    expect(PriceCrossCheck.status(null, 100.0), 'VERI_YOK');
  });
}
