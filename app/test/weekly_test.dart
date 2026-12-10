// Meta ::DEV22 — haftalık özet Flutter kontratı (salt okunur, NO-GO).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/weekly.dart';

void main() {
  test('haftalık özet kontratı + fail-closed', () {
    final w = WeeklySnapshot.fromJson({
      'decisions': 12,
      'net_total': -45.5,
      'top_reasons': [
        {'reason': 'net<=0', 'count': 7}
      ],
      'risk_flags': ['yuksek_drawdown'],
    });
    expect(w.decisions, 12);
    expect(w.netTotal, -45.5);
    expect(w.topReason, 'net<=0');
    expect(w.riskFlags, ['yuksek_drawdown']);

    final empty = WeeklySnapshot.fromJson({});
    expect(empty.decisions, 0);
    expect(empty.netTotal, isNull);
    expect(empty.topReason, '—');
    expect(empty.riskFlags, isEmpty);
  });
}
