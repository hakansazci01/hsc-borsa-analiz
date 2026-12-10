// Meta ::DEV57 — performans paneli Flutter kontratı (salt okunur).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/performance_panel.dart';

void main() {
  test('bütçe paneli kontratı + fail-closed', () {
    final p = BudgetPanel.fromJson({
      'verify_seconds': 110.7,
      'budget_seconds': 300,
      'pytest_count': 1128,
      'exe_bytes': 108135596,
      'apk_bytes': 51420010,
      'replay_fingerprint': 'c21286b73fd6',
      'breaches': 0,
      'verdict': 'NO-GO',
      'live_allowed': false,
    });
    expect(p.verifySeconds, 110.7);
    expect(p.budgetSeconds, 300);
    expect(p.pytestCount, 1128);
    expect(p.fingerprint, 'c21286b73fd6');
    expect(p.breaches, 0);

    final empty = BudgetPanel.fromJson({});
    expect(empty.verifySeconds, isNull);
    expect(empty.budgetSeconds, 300);
    expect(empty.fingerprint, isEmpty);
  });

  test('istemci fail-closed', () async {
    final c = BudgetPanelClient('127.0.0.1:1');
    expect(await c.fetch(), isNull);
  });
}
