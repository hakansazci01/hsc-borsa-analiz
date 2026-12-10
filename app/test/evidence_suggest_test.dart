// Meta ::DEV51 — kanıt önerisi Flutter kontratı (önerir, kaydetmez).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/evidence_suggest.dart';

void main() {
  test('eşik listesi ve öneri kontratı', () {
    expect(kEvidenceCriteria.length, 7);
    expect(kEvidenceCriteria, contains('DSR ≥ 0.95'));

    final s = EvidenceSuggestion(values: {
      'run_id': 'paper-dsr',
      'dsr': 0.009,
      'trials': 200,
      'live_allowed': false,
    });
    expect(s.text('run_id'), 'paper-dsr');
    expect(s.text('dsr'), '0.009');
    expect(s.text('fingerprint'), isEmpty);
  });

  test('istemci fail-closed', () async {
    final c = EvidenceSuggestClient('127.0.0.1:1');
    expect(await c.fetch('DSR ≥ 0.95'), isNull);
  });
}
