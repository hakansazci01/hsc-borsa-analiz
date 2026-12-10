// Meta ::DEV14 — öneri Flutter kontratı (salt okunur, ASLA uygulanmaz).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/suggestions.dart';

void main() {
  test('öneri JSON kontratı + fail-closed', () {
    final s = Suggestion.fromJson({
      'code': 'azalt_turnover',
      'title': 'Turnover azalt',
      'applied': false,
    });
    expect(s.code, 'azalt_turnover');
    expect(s.title, 'Turnover azalt');
    expect(s.applied, false);

    final bad = Suggestion.fromJson({'applied': true});
    expect(bad.code, '');
    expect(bad.applied, true); // sunucu verisi olduğu gibi okunur, uygulanmaz
  });
}
