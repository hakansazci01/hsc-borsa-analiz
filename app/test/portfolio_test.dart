// Meta ::DEV17 — portföy Flutter kontratı (salt okunur, NO-GO).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/portfolio.dart';

void main() {
  test('portföy kontratı + fail-closed', () {
    final p = PortfolioSnapshot.fromJson({
      'symbols': 2,
      'net_total': -50.0,
      'by_symbol': [
        {'symbol': 'BTC_TRY', 'net': -80.0, 'hodl_net': -40.0},
        {'symbol': 'ETH_TRY', 'net': -20.0, 'hodl_net': -30.0},
      ],
    });
    expect(p.symbols, 2);
    expect(p.netTotal, -50.0);
    expect(p.bySymbol.first.symbol, 'BTC_TRY');

    final empty = PortfolioSnapshot.fromJson({});
    expect(empty.symbols, 0);
    expect(empty.netTotal, 0.0);
    expect(empty.bySymbol, isEmpty);
  });
}
