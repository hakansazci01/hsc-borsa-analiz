import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:hive/hive.dart';
import 'package:hsc_borsa_analiz/core/chart_service.dart';
import 'package:hsc_borsa_analiz/core/decisions.dart';
import 'package:hsc_borsa_analiz/core/portfolio.dart';
import 'package:hsc_borsa_analiz/core/offline_cache.dart';
import 'package:hsc_borsa_analiz/core/ws_client.dart';

void main() {
  test('grafik fiyat güncellemesi çevrimdışı önbelleğe yazılır ve geri okunur',
      () async {
    final dir = await Directory.systemTemp.createTemp('hsc_offline_cache_test');
    final cache = OfflineCacheService();
    await cache.initialize(path: dir.path);

    final ws = WsClient('ws://127.0.0.1:1/ws');
    await ChartService().initialize(wsClient: ws);
    ws.messages.add({
      'type': 'price_update',
      'symbol': 'BTCUSDT',
      'open': 100.0,
      'high': 102.0,
      'low': 99.0,
      'close': 101.5,
      'volume': 12.0,
    });

    // unawaited yazma tamamlanana kadar kısa bekle.
    for (var i = 0; i < 20 && cache.getMarketData('BTCUSDT').isEmpty; i++) {
      await Future<void>.delayed(const Duration(milliseconds: 25));
    }
    final rows = cache.getMarketData('BTCUSDT');
    expect(rows.length, 1);
    expect(rows.first.close, 101.5);
    expect(rows.first.source, 'ws');

    // İkinci mum aynı anahtarı ezmez; iki kayıt kalır.
    ws.messages.add({
      'type': 'price_update',
      'symbol': 'BTCUSDT',
      'open': 101.5,
      'high': 103.0,
      'low': 101.0,
      'close': 102.5,
      'volume': 8.0,
    });
    for (var i = 0; i < 20 && cache.getMarketData('BTCUSDT').length < 2; i++) {
      await Future<void>.delayed(const Duration(milliseconds: 25));
    }
    final iki = cache.getMarketData('BTCUSDT');
    expect(iki.length, 2);
    expect(iki.first.close, 102.5);

    // Karar ve portföy önbelleği de yazılıp geri okunur.
    final d = Decision.fromJson({
      'seq': 7,
      'reason_code': 'net<=0',
      'fingerprint': 'fp1',
      'device': 'mobil',
      'status': 'NO-GO',
      'net': -12.5,
      'ts': 1800000000,
    });
    await cache.cacheDecisions([d.toCache()]);
    final kararlar = cache.getDecisions();
    expect(kararlar.length, 1);
    expect(kararlar.first.seq, 7);
    final okunan = Decision.fromCache(kararlar.first);
    expect(okunan.net, '-12.5');
    expect(okunan.timestamp, 1800000000000);

    final snap = PortfolioSnapshot.fromJson({
      'symbols': 2,
      'net_total': -50.0,
      'by_symbol': [
        {'symbol': 'BTC_TRY', 'net': -80.0, 'hodl_net': -40.0},
        {'symbol': 'ETH_TRY', 'net': -20.0, 'hodl_net': -30.0},
      ],
    });
    await cache.cachePortfolio(snap.toCache());
    final portfoy = cache.getPortfolio();
    expect(portfoy.keys.toSet(), {'BTC_TRY', 'ETH_TRY'});
    final geri = PortfolioSnapshot.fromCache(portfoy);
    expect(geri.symbols, 2);
    expect(geri.netTotal, closeTo(-50.0, 1e-9));
    expect(geri.bySymbol.map((e) => e.symbol).toSet(), {'BTC_TRY', 'ETH_TRY'});

    // Sunucudan kalkan sembol önbellekten temizlenir.
    await cache.cachePortfolio({'ETH_TRY': portfoy['ETH_TRY']!});
    expect(cache.getPortfolio().keys.toSet(), {'ETH_TRY'});

    await Hive.close();
    await dir.delete(recursive: true);
  });
}
