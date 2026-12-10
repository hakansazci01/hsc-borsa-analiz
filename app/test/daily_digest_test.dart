// Meta ::DEV42 — günün özeti Flutter kontratı (e-posta YOK, NO-GO).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/daily_digest.dart';

void main() {
  test('özet kontratı + fail-closed', () {
    final d = DailyDigest.fromJson({
      'decisions': 9,
      'nogo_count': 9,
      'net_total': -12.5,
      'top_reason': 'net<=0',
    });
    expect(d.decisions, 9);
    expect(d.nogoCount, 9);
    expect(d.netTotal, -12.5);
    expect(d.topReason, 'net<=0');

    final empty = DailyDigest.fromJson({});
    expect(empty.decisions, 0);
    expect(empty.netTotal, isNull);
  });
}
