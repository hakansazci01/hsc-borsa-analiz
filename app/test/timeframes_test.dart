// Meta ::DEV30 — zaman aralığı Flutter kontratı (salt okuma, NO-GO).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/timeframes.dart';

void main() {
  test('zaman aralığı kontratı + fail-closed', () {
    final s = TimeframeSnapshot.fromJson({
      'rows': [
        {'interval': '5m', 'net': -1.5, 'ok': true},
        {'interval': '1h', 'net': -0.2, 'ok': true},
      ],
      'best_interval': '1h',
    });
    expect(s.rows.length, 2);
    expect(s.rows.first.interval, '5m');
    expect(s.best, '1h');

    final empty = TimeframeSnapshot.fromJson({});
    expect(empty.rows, isEmpty);
    expect(empty.best, isNull);
  });
}
