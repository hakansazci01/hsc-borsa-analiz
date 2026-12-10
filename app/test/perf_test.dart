// Meta ::DEV25 — performans profili Flutter kontratı (salt okunur, NO-GO).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/perf.dart';

void main() {
  test('performans kontratı + fail-closed', () {
    final p = PerfSnapshot.fromJson({
      'render': {'last': 1.2},
      'verify': {'last': 190.0},
      'ws': {'p95_ms': 120.0},
      'breaches': 1,
      'flags': ['render_asimi'],
    });
    expect(p.renderLast, 1.2);
    expect(p.verifyLast, 190.0);
    expect(p.p95Ms, 120.0);
    expect(p.breaches, 1);
    expect(p.flags, ['render_asimi']);

    final empty = PerfSnapshot.fromJson({});
    expect(empty.renderLast, isNull);
    expect(empty.p95Ms, isNull);
    expect(empty.breaches, 0);
  });
}
