// Meta ::DEV28 — karar defteri Flutter kontratı (salt okunur, NO-GO).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/journal.dart';

void main() {
  test('karar defteri kontratı + fail-closed', () {
    final e = JournalEntry.fromJson({
      'reason': 'net<=0: maliyet sonrası kâr yok',
      'net': -12.5,
      'freshness': 'TAZE',
      'risk_flags': ['yuksek_drawdown'],
      'regression': ['net_regresyon'],
    });
    expect(e.reason, contains('net<=0'));
    expect(e.net, '-12.5');
    expect(e.freshness, 'TAZE');
    expect(e.flags.length, 2);

    final empty = JournalEntry.fromJson({});
    expect(empty.reason, '');
    expect(empty.net, isNull);
    expect(empty.flags, isEmpty);
  });
}
