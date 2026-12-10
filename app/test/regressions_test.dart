// Meta ::DEV24 — regresyon alarmı Flutter kontratı (öneri, uygulanmaz).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/regressions.dart';

void main() {
  test('regresyon kontratı + fail-closed', () {
    final a = RegressionAlert.fromJson({
      'code': 'net_regresyon',
      'message': 'NET kötüleşti',
      'rollback_suggestion': 'v1',
      'applied': false,
    });
    expect(a.code, 'net_regresyon');
    expect(a.rollbackSuggestion, 'v1');
    expect(a.applied, false);

    final empty = RegressionAlert.fromJson({});
    expect(empty.code, '');
    expect(empty.rollbackSuggestion, 'yok');
  });
}
