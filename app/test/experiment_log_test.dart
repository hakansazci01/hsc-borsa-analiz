// Meta ::DEV45 — deney kayıt defteri Flutter kontratı (çalıştırma YOK).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/experiment_log.dart';

void main() {
  test('kayıt özeti kontratı + fail-closed', () {
    final s = ExperimentLogSnapshot.fromJson({
      'count': 4,
      'runs': [
        {'id': 'a'},
        {'id': 'b'}
      ],
      'auto_run': false,
      'verdict': 'NO-GO',
    });
    expect(s.count, 4);
    expect(s.shown, 2);
    expect(s.autoRun, false);

    final empty = ExperimentLogSnapshot.fromJson({});
    expect(empty.count, 0);
    expect(empty.shown, 0);
  });
}
