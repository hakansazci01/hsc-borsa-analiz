// Meta ::DEV18 — CSV dışa aktarma Flutter kontratı (fail-closed).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/export.dart';

void main() {
  test('export client fail-closed (erişilemez sunucu)', () async {
    final c = ExportClient('127.0.0.1:1');
    final csv = await c.fetchCsv();
    expect(csv, isNull);
  });
}
