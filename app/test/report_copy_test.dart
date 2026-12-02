// Meta ::DEV39 — rapor kopyalama kontratı (native share YOK, fail-closed).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/report_copy.dart';

void main() {
  test('istemci fail-closed', () async {
    final c = ReportCopyClient('127.0.0.1:1');
    expect(await c.fetch(), isNull);
  });
}
