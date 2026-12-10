// Yazılabilir veri dizini testi (Android'de "/" sorununun regresyonu).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/data_dir.dart';

void main() {
  test('veri dizini yazılabilir ve kalıcı dosya açılabilir', () async {
    final f = appDataFile('hsc_test_${DateTime.now().microsecondsSinceEpoch}');
    await f.writeAsString('deneme');
    expect(await f.readAsString(), 'deneme');
    await f.delete();
    expect(appDataDir().path, isNotEmpty);
  });
}
