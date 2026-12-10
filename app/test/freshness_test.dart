// Meta ::DEV27 — tazelik Flutter kontratı (bayat kanıt geçersiz).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/freshness.dart';

void main() {
  test('tazelik kontratı + fail-closed', () {
    final f = FreshnessSnapshot.fromJson({
      'stale': false,
      'age_sec': 10.0,
      'evidence': 'TAZE',
    });
    expect(f.stale, false);
    expect(f.ageSec, 10.0);
    expect(f.evidence, 'TAZE');

    final stale = FreshnessSnapshot.fromJson({'stale': true});
    expect(stale.stale, true);
    expect(stale.evidence, 'BAYAT');
    expect(stale.ageSec, isNull);
  });
}
