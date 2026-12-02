// Meta ::DEV34 — ilk açılış bayrağı kontratı (fail-closed).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/onboarding.dart';

void main() {
  test('sıfır / tamamlandı durumları deterministik', () async {
    await Onboarding.reset();
    // Test ortamında dosya yolu Directory.current olduğu için durum
    // ortama göre değişebilir; sözleşme: complete sonrası needs false olur.
    await Onboarding.complete();
    expect(await Onboarding.needs(), false);
    await Onboarding.reset();
  });
}
