// Meta ::DEV11 — sağlık paneli Flutter kontratı (salt okunur, NO-GO).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/health_panel.dart';

void main() {
  test('sağlık paneli JSON kontratı + fail-closed', () {
    final h = HealthSnapshot.fromJson({
      'verdict': 'NO-GO',
      'live_allowed': false,
      'latency': {'p95_ms': 12.3},
      'sync': {'head_seq': 42},
      'decisions': {
        'count': 2,
        'top_reasons': [
          {'reason': 'net<=0', 'count': 2}
        ]
      },
    });
    expect(h.verdict, 'NO-GO');
    expect(h.latencyP95, '12.3 ms');
    expect(h.headSeq, '42');
    expect(h.decisionCount, 2);
    expect(h.topReason, 'net<=0');

    final empty = HealthSnapshot.fromJson({});
    expect(empty.latencyP95, 'N/A');
    expect(empty.decisionCount, 0);
    expect(empty.topReason, '—');
  });
}
