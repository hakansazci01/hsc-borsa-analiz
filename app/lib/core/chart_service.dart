// HSC Borsa Analiz - Chart Service
// Multi-timeframe charts with technical indicators using fl_chart
import 'dart:async';
import 'dart:math' as math;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import 'ws_client.dart';
import 'offline_cache.dart';

/// Timeframe enumeration
enum ChartTimeframe {
  m1('1m', Duration(minutes: 1)),
  m5('5m', Duration(minutes: 5)),
  m15('15m', Duration(minutes: 15)),
  m30('30m', Duration(minutes: 30)),
  h1('1h', Duration(hours: 1)),
  h4('4h', Duration(hours: 4)),
  d1('1d', Duration(days: 1)),
  w1('1w', Duration(days: 7));

  const ChartTimeframe(this.label, this.duration);
  final String label;
  final Duration duration;
}

/// Chart data point
class ChartPoint {
  final DateTime time;
  final double open;
  final double high;
  final double low;
  final double close;
  final double volume;

  ChartPoint({
    required this.time,
    required this.open,
    required this.high,
    required this.low,
    required this.close,
    required this.volume,
  });

  factory ChartPoint.fromMarketData(dynamic data) {
    return ChartPoint(
      time: data['timestamp'] is int
          ? DateTime.fromMillisecondsSinceEpoch(data['timestamp'])
          : DateTime.parse(data['timestamp']),
      open: (data['open'] as num).toDouble(),
      high: (data['high'] as num).toDouble(),
      low: (data['low'] as num).toDouble(),
      close: (data['close'] as num).toDouble(),
      volume: (data['volume'] as num).toDouble(),
    );
  }
}

/// Technical indicator data
class IndicatorData {
  final String name;
  final List<FlSpot> points;
  final Color color;
  final bool visible;

  IndicatorData({
    required this.name,
    required this.points,
    required this.color,
    this.visible = true,
  });
}

/// Chart service for managing multi-timeframe charts
class ChartService {
  static final ChartService _instance = ChartService._internal();
  factory ChartService() => _instance;
  ChartService._internal();

  ChartTimeframe _currentTimeframe = ChartTimeframe.m15;
  String _currentSymbol = 'BTCUSDT';
  final Map<String, List<ChartPoint>> _cachedData = {};
  final Map<String, Map<String, IndicatorData>> _indicators = {};
  final StreamController<ChartUpdate> _updateController =
      StreamController.broadcast();

  Stream<ChartUpdate> get updates => _updateController.stream;

  ChartTimeframe get currentTimeframe => _currentTimeframe;
  String get currentSymbol => _currentSymbol;

  Future<void> initialize({required WsClient wsClient}) async {
    // Listen for price updates from WebSocket
    wsClient.messages.stream.listen((msg) {
      if (msg is Map && msg['type'] == 'price_update') {
        _handlePriceUpdate(msg.cast<String, dynamic>());
      }
    });

    // Load cached data: önbellek servisi henüz açılmamışsa önce aç.
    try {
      await OfflineCacheService().initialize();
    } catch (_) {}
    await _loadCachedData();
  }

  void _handlePriceUpdate(Map<String, dynamic> msg) {
    final symbol = msg['symbol'] as String?;
    if (symbol == null || symbol != _currentSymbol) return;

    final point = ChartPoint(
      time: DateTime.now(),
      open: (msg['open'] as num).toDouble(),
      high: (msg['high'] as num).toDouble(),
      low: (msg['low'] as num).toDouble(),
      close: (msg['close'] as num).toDouble(),
      volume: (msg['volume'] as num).toDouble(),
    );

    _addPoint(symbol, point);
    _updateController.add(ChartUpdate(symbol: symbol, point: point));
    // Çevrimdışı grafik için son mumları kalıcı önbelleğe yaz.
    unawaited(_cachePoint(symbol, point));
  }

  Future<void> _cachePoint(String symbol, ChartPoint point) async {
    try {
      await OfflineCacheService().cacheMarketData(
        symbol: symbol,
        source: 'ws',
        timestamp: point.time,
        open: point.open,
        high: point.high,
        low: point.low,
        close: point.close,
        volume: point.volume,
      );
    } catch (_) {
      // Önbellek yazılamazsa canlı grafik akışı etkilenmez.
    }
  }

  void _addPoint(String symbol, ChartPoint point) {
    final data = _cachedData.putIfAbsent(symbol, () => []);
    data.add(point);

    // Keep only last 5000 points
    if (data.length > 5000) {
      data.removeRange(0, data.length - 5000);
    }

    // Recalculate indicators
    _recalculateIndicators(symbol);
  }

  Future<void> _loadCachedData() async {
    final cache = OfflineCacheService();
    final symbols = ['BTCUSDT', 'ETHUSDT', 'THYAO', 'ASELS'];

    for (final symbol in symbols) {
      final cached = cache.getMarketData(symbol);
      if (cached.isNotEmpty) {
        _cachedData[symbol] = cached
            .reversed
            .map((c) => ChartPoint(
                  time: c.time,
                  open: c.open,
                  high: c.high,
                  low: c.low,
                  close: c.close,
                  volume: c.volume,
                ))
            .toList();
        _recalculateIndicators(symbol);
      }
    }
  }

  void _recalculateIndicators(String symbol) {
    final data = _cachedData[symbol];
    if (data == null || data.length < 50) return;

    final closes = data.map((p) => p.close).toList();
    final volumes = data.map((p) => p.volume).toList();

    final indicators = <String, IndicatorData>{};

    // EMA 12, 26
    indicators['EMA12'] = IndicatorData(
      name: 'EMA 12',
      points: _calculateEMA(closes, 12),
      color: Colors.blue,
    );
    indicators['EMA26'] = IndicatorData(
      name: 'EMA 26',
      points: _calculateEMA(closes, 26),
      color: Colors.orange,
    );

    // RSI
    indicators['RSI'] = IndicatorData(
      name: 'RSI',
      points: _calculateRSI(closes, 14),
      color: Colors.purple,
    );

    // Bollinger Bands
    final bb = _calculateBollingerBands(closes, 20, 2.0);
    indicators['BB_UP'] = IndicatorData(
      name: 'BB Upper',
      points: bb['upper']!,
      color: Colors.grey,
    );
    indicators['BB_MID'] = IndicatorData(
      name: 'BB Middle',
      points: bb['middle']!,
      color: Colors.grey,
    );
    indicators['BB_LOW'] = IndicatorData(
      name: 'BB Lower',
      points: bb['lower']!,
      color: Colors.grey,
    );

    // MACD
    final macd = _calculateMACD(closes);
    indicators['MACD'] = IndicatorData(
      name: 'MACD',
      points: macd['macd']!,
      color: Colors.blue,
    );
    indicators['MACD_SIGNAL'] = IndicatorData(
      name: 'MACD Signal',
      points: macd['signal']!,
      color: Colors.red,
    );
    indicators['MACD_HIST'] = IndicatorData(
      name: 'MACD Hist',
      points: macd['hist']!,
      color: Colors.green,
    );

    // Volume SMA
    indicators['VOL_SMA'] = IndicatorData(
      name: 'Volume SMA',
      points: _calculateSMA(volumes.map((e) => e.toDouble()).toList(), 20),
      color: Colors.teal,
    );

    _indicators[symbol] = indicators;
  }

  List<FlSpot> _calculateSMA(List<double> values, int period) {
    if (values.length < period) return [];

    final result = <FlSpot>[];
    for (int i = period - 1; i < values.length; i++) {
      double sum = 0;
      for (int j = 0; j < period; j++) {
        sum += values[i - j];
      }
      result.add(FlSpot(i.toDouble(), sum / period));
    }
    return result;
  }

  List<FlSpot> _calculateEMA(List<double> values, int period) {
    if (values.length < period) return [];

    final k = 2.0 / (period + 1);
    final result = <FlSpot>[];
    double ema = values.take(period).reduce((a, b) => a + b) / period;
    result.add(FlSpot((period - 1).toDouble(), ema));

    for (int i = period; i < values.length; i++) {
      ema = values[i] * k + ema * (1 - k);
      result.add(FlSpot(i.toDouble(), ema));
    }
    return result;
  }

  List<FlSpot> _calculateRSI(List<double> values, int period) {
    if (values.length < period + 1) return [];

    final result = <FlSpot>[];
    final gains = <double>[];
    final losses = <double>[];

    for (int i = 1; i < values.length; i++) {
      final change = values[i] - values[i - 1];
      gains.add(change > 0 ? change : 0);
      losses.add(change < 0 ? -change : 0);
    }

    double avgGain = gains.take(period).reduce((a, b) => a + b) / period;
    double avgLoss = losses.take(period).reduce((a, b) => a + b) / period;

    for (int i = period; i < gains.length; i++) {
      avgGain = (avgGain * (period - 1) + gains[i]) / period;
      avgLoss = (avgLoss * (period - 1) + losses[i]) / period;

      final rs = avgLoss == 0 ? 100.0 : avgGain / avgLoss;
      final rsi = 100 - (100 / (1 + rs));
      result.add(FlSpot((i + 1).toDouble(), rsi));
    }
    return result;
  }

  Map<String, List<FlSpot>> _calculateBollingerBands(
      List<double> values, int period, double stdDev) {
    if (values.length < period) return {'upper': [], 'middle': [], 'lower': []};

    final upper = <FlSpot>[];
    final middle = <FlSpot>[];
    final lower = <FlSpot>[];

    for (int i = period - 1; i < values.length; i++) {
      final slice = values.sublist(i - period + 1, i + 1);
      final mean = slice.reduce((a, b) => a + b) / period;
      final variance =
          slice.map((v) => math.pow(v - mean, 2)).reduce((a, b) => a + b) /
              period;
      final std = math.sqrt(variance);

      middle.add(FlSpot(i.toDouble(), mean));
      upper.add(FlSpot(i.toDouble(), mean + stdDev * std));
      lower.add(FlSpot(i.toDouble(), mean - stdDev * std));
    }

    return {'upper': upper, 'middle': middle, 'lower': lower};
  }

  Map<String, List<FlSpot>> _calculateMACD(List<double> values) {
    final ema12 = _calculateEMA(values, 12);
    final ema26 = _calculateEMA(values, 26);

    if (ema12.length < 26 || ema26.length < 26) {
      return {'macd': [], 'signal': [], 'hist': []};
    }

    // Align MACD (starts at index 25 for EMA26)
    final macd = <FlSpot>[];
    for (int i = 0; i < ema12.length - 13; i++) {
      macd.add(FlSpot(
        ema12[i + 13].x,
        ema12[i + 13].y - ema26[i].y,
      ));
    }

    // Signal line (EMA 9 of MACD)
    final macdValues = macd.map((p) => p.y).toList();
    final signal = _calculateEMA(macdValues, 9);

    // Histogram
    final hist = <FlSpot>[];
    for (int i = 0; i < macd.length && i < signal.length; i++) {
      hist.add(FlSpot(macd[i].x, macd[i].y - signal[i].y));
    }

    return {'macd': macd, 'signal': signal, 'hist': hist};
  }

  void setSymbol(String symbol) {
    _currentSymbol = symbol;
    _updateController.add(ChartUpdate(symbol: symbol));
  }

  void setTimeframe(ChartTimeframe timeframe) {
    _currentTimeframe = timeframe;
    _updateController.add(ChartUpdate(timeframe: timeframe));
  }

  List<ChartPoint> getData(String symbol, {int limit = 500}) {
    final data = _cachedData[symbol] ?? [];
    return data.length > limit ? data.sublist(data.length - limit) : data;
  }

  Map<String, IndicatorData> getIndicators(String symbol) {
    return _indicators[symbol] ?? {};
  }

  void dispose() {
    _updateController.close();
  }
}

class ChartUpdate {
  final String? symbol;
  final ChartTimeframe? timeframe;
  final ChartPoint? point;

  ChartUpdate({this.symbol, this.timeframe, this.point});
}
