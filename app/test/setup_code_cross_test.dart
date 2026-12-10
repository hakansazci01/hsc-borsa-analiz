// PC'nin ürettiği HSC1 kurulum kodunu mobil çözücü doğru okuyor mu?
// Koşum: flutter test --dart-define=TEST_SETUP_CODE=... --dart-define=TEST_EXPECT_HOST=...
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/setup_code.dart';

void main() {
  test('PC üretimi kurulum kodunu mobil çözer', () {
    const kod = String.fromEnvironment('TEST_SETUP_CODE');
    const beklenen = String.fromEnvironment('TEST_EXPECT_HOST');
    if (kod.isEmpty) {
      return; // normal test koşusunda atlanır
    }
    expect(beklenen, isNotEmpty);
    expect(SetupCode.decode(kod), beklenen);
  });
}
