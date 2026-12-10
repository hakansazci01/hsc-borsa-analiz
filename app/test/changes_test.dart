// Meta ::DEV16 — değişim bildirimi Flutter kontratı (push YOK, NO-GO).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/changes.dart';

void main() {
  test('değişim kontratı + fail-closed', () {
    final a = ChangeAlert.fromJson({
      'has_change': true,
      'changes': ['Skor eğilimi değişti: bozuluyor → iyilesiyor']
    });
    expect(a.hasChange, true);
    expect(a.changes.first, contains('eğilimi değişti'));

    final empty = ChangeAlert.fromJson({});
    expect(empty.hasChange, false);
    expect(empty.changes, isEmpty);
  });
}
