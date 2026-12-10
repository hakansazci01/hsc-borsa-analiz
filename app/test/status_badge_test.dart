// Meta ::DEV36 — özet rozeti kontratı (fail-closed).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/status_badge.dart';

void main() {
  test('bağlı + taze → NET gösterilir, NO-GO korunur', () {
    final b = SummaryBadge.build(
        connected: true,
        stale: false,
        net: -12.5,
        confirmedAt: DateTime(2026, 11, 25, 20, 30));
    expect(b.verdict, 'NO-GO');
    expect(b.netText, '₺-12.50');
    expect(b.detail, contains('20:30'));
    expect(b.stale, false);
  });

  test('kopuk/bayat/veri yok → N/A, fail-closed', () {
    final a = SummaryBadge.build(connected: false, stale: false, net: -1.0);
    expect(a.netText, 'N/A');
    expect(a.verdict, 'NO-GO');
    expect(a.stale, true);

    final s = SummaryBadge.build(connected: true, stale: true, net: -1.0);
    expect(s.netText, 'N/A');
    expect(s.detail, contains('VERİ BAYAT'));

    final n = SummaryBadge.build(connected: true, stale: false, net: null);
    expect(n.netText, 'N/A');
  });
}
