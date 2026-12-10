// Meta ::DEV13 — run geçmişi Flutter kontratı (salt okunur, NO-GO).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/run_history.dart';

void main() {
  test('run geçmişi nokta kontratı + fail-closed', () {
    final p = HistoryPoint.fromJson({
      'at': '2026-11-25T15:00:00',
      'net': -12.5,
      'reason': 'net<=0: maliyet sonrası kâr yok',
    });
    expect(p.net, -12.5);
    expect(p.reason, contains('net<=0'));

    final bad = HistoryPoint.fromJson({'net': 'bozuk'});
    expect(bad.net, 0.0);
    expect(bad.at, '');
  });
}
