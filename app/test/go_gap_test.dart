// Meta ::DEV43 — GO açık hesap Flutter kontratı (GO vermez).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/go_gap.dart';

void main() {
  test('açık hesap kontratı + fail-closed', () {
    final g = GoGap.fromJson({
      'gap_count': 3,
      'evidence_entered': 1,
      'next_evidence': ['DSR ≥ 0.95', 'PBO < 0.10'],
    });
    expect(g.gapCount, 3);
    expect(g.evidenceEntered, 1);
    expect(g.nextEvidence.length, 2);

    final empty = GoGap.fromJson({});
    expect(empty.gapCount, 0);
    expect(empty.evidenceEntered, 0);
    expect(empty.nextEvidence, isEmpty);
  });
}
