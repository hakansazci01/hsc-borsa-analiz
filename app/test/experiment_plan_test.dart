// Meta ::DEV44 — kağıt üstü deney planı Flutter kontratı (otomatik çalıştırma YOK).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/experiment_plan.dart';

void main() {
  test('plan kontratı + fail-closed', () {
    final p = ExperimentPlan.fromJson({
      'experiment_count': 7,
      'total_trials': 424,
      'auto_run': false,
      'verdict': 'NO-GO',
      'experiments': [
        {'code': 'DSR ≥ 0.95'},
        {'code': 'PBO < 0.10'},
      ],
    });
    expect(p.experimentCount, 7);
    expect(p.totalTrials, 424);
    expect(p.autoRun, false);
    expect(p.codes.length, 2);

    final empty = ExperimentPlan.fromJson({});
    expect(empty.experimentCount, 0);
    expect(empty.codes, isEmpty);
  });
}
