// Meta ::DEV29 — denetim raporu Flutter kontratı (salt okunur, NO-GO).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/audit_report.dart';

void main() {
  test('rapor kontratı + fail-closed', () {
    final r = AuditReport.fromJson({'sha256': 'abc', 'count': 7});
    expect(r.sha256, 'abc');
    expect(r.entries, 7);

    final empty = AuditReport.fromJson({});
    expect(empty.sha256, '');
    expect(empty.entries, 0);
  });
}
