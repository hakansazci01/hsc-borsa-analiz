// Meta ::DEV21 — risk Flutter kontratı (salt okunur, NO-GO).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/risk.dart';

void main() {
  test('risk kontratı + fail-closed', () {
    final r = RiskSnapshot.fromJson({
      'max_drawdown': 60.0,
      'volatility': 12.5,
      'samples': 4,
      'concentration': {'symbol': 'BTC_TRY', 'share': 0.8},
    });
    expect(r.drawdown, 60.0);
    expect(r.volatility, 12.5);
    expect(r.topSymbol, 'BTC_TRY');
    expect(r.share, 0.8);

    final empty = RiskSnapshot.fromJson({});
    expect(empty.drawdown, 0.0);
    expect(empty.volatility, isNull);
    expect(empty.topSymbol, '—');
  });
}
