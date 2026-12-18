import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:hive/hive.dart';
import 'package:hsc_borsa_analiz/core/chart_service.dart';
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

    await Hive.close();
    await dir.delete(recursive: true);
  });
}
