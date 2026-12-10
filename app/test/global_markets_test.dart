// Meta ::DEV74 — dünya borsaları Flutter kontratı (salt okunur).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/global_markets.dart';

void main() {
  test('iç içe yapı kontratı', () {
    final g = GlobalMarkets.fromJson({
      'exchange_count': 30,
      'symbol_count': 90,
      'regions': [
        {'region': 'Avrupa'},
        {'region': 'Asya'}
      ],
      'verdict': 'NO-GO',
      'go': false,
    });
    expect(g.exchangeCount, 30);
    expect(g.symbolCount, 90);
    expect(g.regionCount, 2);

    final empty = GlobalMarkets.fromJson({});
    expect(empty.exchangeCount, 0);
    expect(empty.regionCount, 0);
  });

  test('istemci fail-closed', () async {
    final c = GlobalMarketsClient('127.0.0.1:1');
    expect(await c.fetch(), isNull);
  });
}
