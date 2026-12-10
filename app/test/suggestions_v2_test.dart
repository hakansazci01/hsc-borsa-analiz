// Meta ::DEV31 — öneri v2 Flutter kontratı (uygulama YOK).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/suggestions_v2.dart';

void main() {
  test('birleşik öneri kontratı + fail-closed', () {
    final s = SuggestionV2.fromJson({
      'actions': [
        {'title': 'Risk ve regresyon birlikte kötüleşti'}
      ],
      'count': 1,
    });
    expect(s.count, 1);
    expect(s.titles.first, contains('regresyon'));

    final empty = SuggestionV2.fromJson({});
    expect(empty.count, 0);
    expect(empty.titles, isEmpty);
  });
}
