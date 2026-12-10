// Meta ::DEV23 — parametre sürümü Flutter kontratı (kağıt üstü, NO-GO).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/param_versions.dart';

void main() {
  test('sürüm kontratı + fail-closed', () {
    final v = ParamVersion.fromJson({
      'version': 3,
      'sha256': 'abc123',
      'at': '2026-11-25T10:00:00',
      'rolled_back_from': 1,
    });
    expect(v.version, 3);
    expect(v.sha256, 'abc123');
    expect(v.rolledBackFrom, 1);

    final empty = ParamVersion.fromJson({});
    expect(empty.version, 0);
    expect(empty.rolledBackFrom, isNull);
  });
}
