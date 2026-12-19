// HSC Borsa Analiz - Offline Cache Service
// Hive-based local storage for offline-first operation
import 'package:hive_flutter/hive_flutter.dart';
import 'package:path_provider/path_provider.dart';

part 'offline_cache.g.dart';

@HiveType(typeId: 0)
class CachedMarketData extends HiveObject {
  @HiveField(0)
  String symbol;

  @HiveField(1)
  String source;

  @HiveField(2)
  int timestamp;

  @HiveField(3)
  double open;

  @HiveField(4)
  double high;

  @HiveField(5)
  double low;

  @HiveField(6)
  double close;

  @HiveField(7)
  double volume;

  @HiveField(8)
  double? bid;

  @HiveField(9)
  double? ask;

  CachedMarketData({
    required this.symbol,
    required this.source,
    required this.timestamp,
    required this.open,
    required this.high,
    required this.low,
    required this.close,
    required this.volume,
    this.bid,
    this.ask,
  });

  DateTime get time => DateTime.fromMillisecondsSinceEpoch(timestamp);
}

@HiveType(typeId: 1)
class CachedDecision extends HiveObject {
  @HiveField(0)
  int seq;

  @HiveField(1)
  String reasonCode;

  @HiveField(2)
  String fingerprint;

  @HiveField(3)
  String device;

  @HiveField(4)
  String status;

  @HiveField(5)
  double net;

  @HiveField(6)
  int timestamp;

  CachedDecision({
    required this.seq,
    required this.reasonCode,
    required this.fingerprint,
    required this.device,
    required this.status,
    required this.net,
    required this.timestamp,
  });
}

@HiveType(typeId: 2)
class CachedPortfolioPosition extends HiveObject {
  @HiveField(0)
  String symbol;

  @HiveField(1)
  double net;

  @HiveField(2)
  double? hodlNet;

  @HiveField(3)
  double quantity;

  @HiveField(4)
  double avgEntryPrice;

  @HiveField(5)
  double currentPrice;

  @HiveField(6)
  double unrealizedPnl;

  @HiveField(7)
  double realizedPnl;

  CachedPortfolioPosition({
    required this.symbol,
    required this.net,
    this.hodlNet,
    required this.quantity,
    required this.avgEntryPrice,
    required this.currentPrice,
    required this.unrealizedPnl,
    required this.realizedPnl,
  });
}

@HiveType(typeId: 3)
class CachedSettings extends HiveObject {
  @override
  @HiveField(0)
  String key;

  @HiveField(1)
  String value;

  CachedSettings({required this.key, required this.value});
}

class OfflineCacheService {
  static final OfflineCacheService _instance = OfflineCacheService._internal();
  factory OfflineCacheService() => _instance;
  OfflineCacheService._internal();

  static const String _marketDataBox = 'market_data';
  static const String _decisionsBox = 'decisions';
  static const String _portfolioBox = 'portfolio';
  static const String _settingsBox = 'settings';

  Box<CachedMarketData>? _marketDataBoxRef;
  Box<CachedDecision>? _decisionsBoxRef;
  Box<CachedPortfolioPosition>? _portfolioBoxRef;
  Box<CachedSettings>? _settingsBoxRef;

  bool _initialized = false;

  Future<void> initialize({String? path}) async {
    if (_initialized) return;

    if (path != null) {
      Hive.init(path);
    } else {
      final appDocDir = await getApplicationDocumentsDirectory();
      await Hive.initFlutter(appDocDir.path);
    }

    // Register adapters
    Hive.registerAdapter(CachedMarketDataAdapter());
    Hive.registerAdapter(CachedDecisionAdapter());
    Hive.registerAdapter(CachedPortfolioPositionAdapter());
    Hive.registerAdapter(CachedSettingsAdapter());

    // Open boxes
    _marketDataBoxRef = await Hive.openBox<CachedMarketData>(_marketDataBox);
    _decisionsBoxRef = await Hive.openBox<CachedDecision>(_decisionsBox);
    _portfolioBoxRef =
        await Hive.openBox<CachedPortfolioPosition>(_portfolioBox);
    _settingsBoxRef = await Hive.openBox<CachedSettings>(_settingsBox);

    _initialized = true;
  }

  // Market Data Cache
  Future<void> cacheMarketData({
    required String symbol,
    required String source,
    required DateTime timestamp,
    required double open,
    required double high,
    required double low,
    required double close,
    required double volume,
    double? bid,
    double? ask,
  }) async {
    if (!_initialized) await initialize();

    final key = '${symbol}_${source}_${timestamp.millisecondsSinceEpoch}';
    final data = CachedMarketData(
      symbol: symbol,
      source: source,
      timestamp: timestamp.millisecondsSinceEpoch,
      open: open,
      high: high,
      low: low,
      close: close,
      volume: volume,
      bid: bid,
      ask: ask,
    );

    await _marketDataBoxRef!.put(key, data);

    // Keep only last 1000 entries per symbol
    final keys = _marketDataBoxRef!.keys
        .where((k) => k.toString().startsWith('${symbol}_'))
        .toList();
    if (keys.length > 1000) {
      keys.sort((a, b) => (_marketDataBoxRef!.get(a)!.timestamp)
          .compareTo(_marketDataBoxRef!.get(b)!.timestamp));
      for (int i = 0; i < keys.length - 1000; i++) {
        await _marketDataBoxRef!.delete(keys[i]);
      }
    }
  }

  List<CachedMarketData> getMarketData(String symbol, {String? source}) {
    if (!_initialized) return [];

    return _marketDataBoxRef!.values
        .where(
            (d) => d.symbol == symbol && (source == null || d.source == source))
        .toList()
      ..sort((a, b) => b.timestamp.compareTo(a.timestamp));
  }

  CachedMarketData? getLatestMarketData(String symbol, {String? source}) {
    final list = getMarketData(symbol, source: source);
    return list.isNotEmpty ? list.first : null;
  }

  // Decisions Cache
  Future<void> cacheDecisions(List<CachedDecision> decisions) async {
    if (!_initialized) await initialize();

    for (final d in decisions) {
      await _decisionsBoxRef!.put(d.seq, d);
    }

    // Keep only last 500 decisions
    final keys = _decisionsBoxRef!.keys.cast<int>().toList()..sort();
    if (keys.length > 500) {
      for (int i = 0; i < keys.length - 500; i++) {
        await _decisionsBoxRef!.delete(keys[i]);
      }
    }
  }

  List<CachedDecision> getDecisions({int limit = 50}) {
    if (!_initialized) return [];

    final keys = _decisionsBoxRef!.keys.cast<int>().toList()
      ..sort((a, b) => b.compareTo(a));
    return keys.take(limit).map((k) => _decisionsBoxRef!.get(k)!).toList();
  }

  // Portfolio Cache
  Future<void> cachePortfolio(
      Map<String, CachedPortfolioPosition> positions) async {
    if (!_initialized) await initialize();

    // Sunucudan kalkan semboller önbellekte bayat kalmasın.
    final stale = _portfolioBoxRef!.keys
        .where((k) => !positions.containsKey(k))
        .toList();
    for (final k in stale) {
      await _portfolioBoxRef!.delete(k);
    }
    for (final entry in positions.entries) {
      await _portfolioBoxRef!.put(entry.key, entry.value);
    }
  }

  Map<String, CachedPortfolioPosition> getPortfolio() {
    if (!_initialized) return {};

    return Map.fromEntries(
      _portfolioBoxRef!.keys
          .map((k) => MapEntry(k as String, _portfolioBoxRef!.get(k)!)),
    );
  }

  // Settings Cache
  Future<void> setSetting(String key, String value) async {
    if (!_initialized) await initialize();
    await _settingsBoxRef!.put(key, CachedSettings(key: key, value: value));
  }

  String? getSetting(String key) {
    if (!_initialized) return null;
    return _settingsBoxRef!.get(key)?.value;
  }

  Future<void> clearAll() async {
    if (!_initialized) await initialize();
    await _marketDataBoxRef!.clear();
    await _decisionsBoxRef!.clear();
    await _portfolioBoxRef!.clear();
    await _settingsBoxRef!.clear();
  }

  Future<Map<String, dynamic>> getCacheStats() async {
    if (!_initialized) return {};

    return {
      'marketDataEntries': _marketDataBoxRef!.length,
      'decisionEntries': _decisionsBoxRef!.length,
      'portfolioPositions': _portfolioBoxRef!.length,
      'settingsEntries': _settingsBoxRef!.length,
    };
  }
}
