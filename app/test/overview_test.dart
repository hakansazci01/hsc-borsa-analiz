// Meta ::DEV41 — sistem özeti Flutter kontratı (salt okunur, NO-GO).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/overview.dart';

void main() {
  test('özet kontratı + fail-closed', () {
    final o = SystemOverview.fromJson({
      'freshness': 'TAZE',
      'risk': {'max_drawdown': -12.0},
      'last_decision': {'net': -3.5, 'reason': 'net<=0'},
      'regressions': ['net_regresyon'],
    });
    expect(o.freshness, 'TAZE');
    expect(o.drawdown, -12.0);
    expect(o.lastNet, -3.5);
    expect(o.regressions, ['net_regresyon']);

    final empty = SystemOverview.fromJson({});
    expect(empty.freshness, 'BAYAT');
    expect(empty.lastNet, isNull);
    expect(empty.regressions, isEmpty);
  });
}
