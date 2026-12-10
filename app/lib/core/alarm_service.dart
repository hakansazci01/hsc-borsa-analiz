// HSC Borsa Analiz - Alarm Service
// Price alerts, indicator alerts, risk alerts with local notifications
import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';

import 'ws_client.dart';
import 'chart_service.dart';

/// Alarm types
enum AlarmType {
  priceAbove('Fiyat Üstü', Icons.arrow_upward, Colors.green),
  priceBelow('Fiyat Altı', Icons.arrow_downward, Colors.red),
  priceCrossUp('Yukarı Kırılım', Icons.trending_up, Colors.blue),
  priceCrossDown('Aşağı Kırılım', Icons.trending_down, Colors.orange),
  indicatorCross('İndikatör Kesişimi', Icons.compare_arrows, Colors.purple),
  rsiOverbought('RSI Aşırı Alım', Icons.warning, Colors.red),
  rsiOversold('RSI Aşırı Satım', Icons.warning_amber, Colors.green),
  macdCross('MACD Kesişimi', Icons.compare_arrows, Colors.blue),
  bollingerTouch('Bollinger Dokunma', Icons.expand, Colors.grey),
  volumeSpike('Hacim Patlaması', Icons.volume_up, Colors.teal),
  riskLimit('Risk Limiti', Icons.shield, Colors.red),
  drawdownLimit('Drawdown Limiti', Icons.trending_down, Colors.red),
  connectionLost('Bağlantı Koptu', Icons.cloud_off, Colors.red),
  strategySignal('Strateji Sinyali', Icons.flash_on, Colors.amber);

  const AlarmType(this.label, this.icon, this.color);
  final String label;
  final IconData icon;
  final Color color;
}

/// Alarm condition
enum AlarmCondition {
  greaterThan('Büyüktür'),
  lessThan('Küçüktür'),
  crossesAbove('Yukarı Kırar'),
  crossesBelow('Aşağı Kırar'),
  equals('Eşittir'),
  percentChange('Yüzde Değişim');

  const AlarmCondition(this.label);
  final String label;
}

/// Alarm severity
enum AlarmSeverity {
  info('Bilgi', Colors.blue),
  warning('Uyarı', Colors.orange),
  critical('Kritik', Colors.red);

  const AlarmSeverity(this.label, this.color);
  final String label;
  final Color color;
}

/// Alarm model
class PriceAlarm {
  final String id;
  final String symbol;
  final AlarmType type;
  final AlarmCondition condition;
  final double targetValue;
  final double? secondaryValue; // For crossover conditions
  final AlarmSeverity severity;
  final bool enabled;
  final bool triggered;
  final DateTime createdAt;
  final DateTime? triggeredAt;
  final String? note;
  final Map<String, dynamic> metadata; // Indicator-specific params

  PriceAlarm({
    required this.id,
    required this.symbol,
    required this.type,
    required this.condition,
    required this.targetValue,
    this.secondaryValue,
    this.severity = AlarmSeverity.warning,
    this.enabled = true,
    this.triggered = false,
    DateTime? createdAt,
    this.triggeredAt,
    this.note,
    this.metadata = const {},
  }) : createdAt = createdAt ?? DateTime.now();

  PriceAlarm copyWith({
    String? id,
    String? symbol,
    AlarmType? type,
    AlarmCondition? condition,
    double? targetValue,
    double? secondaryValue,
    AlarmSeverity? severity,
    bool? enabled,
    bool? triggered,
    DateTime? createdAt,
    DateTime? triggeredAt,
    String? note,
    Map<String, dynamic>? metadata,
  }) {
    return PriceAlarm(
      id: id ?? this.id,
      symbol: symbol ?? this.symbol,
      type: type ?? this.type,
      condition: condition ?? this.condition,
      targetValue: targetValue ?? this.targetValue,
      secondaryValue: secondaryValue ?? this.secondaryValue,
      severity: severity ?? this.severity,
      enabled: enabled ?? this.enabled,
      triggered: triggered ?? this.triggered,
      createdAt: createdAt ?? this.createdAt,
      triggeredAt: triggeredAt ?? this.triggeredAt,
      note: note ?? this.note,
      metadata: metadata ?? this.metadata,
    );
  }

  Map<String, dynamic> toJson() => {
        'id': id,
        'symbol': symbol,
        'type': type.name,
        'condition': condition.name,
        'targetValue': targetValue,
        'secondaryValue': secondaryValue,
        'severity': severity.name,
        'enabled': enabled,
        'triggered': triggered,
        'createdAt': createdAt.toIso8601String(),
        'triggeredAt': triggeredAt?.toIso8601String(),
        'note': note,
        'metadata': metadata,
      };

  factory PriceAlarm.fromJson(Map<String, dynamic> json) {
    return PriceAlarm(
      id: json['id'],
      symbol: json['symbol'],
      type: AlarmType.values.firstWhere((e) => e.name == json['type']),
      condition:
          AlarmCondition.values.firstWhere((e) => e.name == json['condition']),
      targetValue: (json['targetValue'] as num).toDouble(),
      secondaryValue: (json['secondaryValue'] as num?)?.toDouble(),
      severity:
          AlarmSeverity.values.firstWhere((e) => e.name == json['severity']),
      enabled: json['enabled'] as bool? ?? true,
      triggered: json['triggered'] as bool? ?? false,
      createdAt: DateTime.parse(json['createdAt']),
      triggeredAt: json['triggeredAt'] != null
          ? DateTime.parse(json['triggeredAt'])
          : null,
      note: json['note'],
      metadata: Map<String, dynamic>.from(json['metadata'] ?? {}),
    );
  }
}

/// Alarm service for monitoring and triggering alerts
class AlarmService {
  static final AlarmService _instance = AlarmService._internal();
  factory AlarmService() => _instance;
  AlarmService._internal();

  final List<PriceAlarm> _alarms = [];
  final FlutterLocalNotificationsPlugin _notifications =
      FlutterLocalNotificationsPlugin();
  final StreamController<AlarmEvent> _eventController =
      StreamController.broadcast();
  WsClient? _wsClient;
  ChartService? _chartService;
  bool _initialized = false;

  Stream<AlarmEvent> get events => _eventController.stream;
  List<PriceAlarm> get alarms => List.unmodifiable(_alarms);

  Future<void> initialize(
      {required WsClient wsClient, required ChartService chartService}) async {
    if (_initialized) return;

    _wsClient = wsClient;
    _chartService = chartService;

    // Initialize notifications
    await _initNotifications();

    // Listen for price updates
    _wsClient?.messages.stream.listen(_handlePriceUpdate);

    // Listen for chart data
    _chartService?.updates.listen(_handleChartUpdate);

    _initialized = true;
  }

  Future<void> _initNotifications() async {
    const androidInit = AndroidInitializationSettings('@mipmap/ic_launcher');
    const iosInit = DarwinInitializationSettings(
      requestAlertPermission: true,
      requestBadgePermission: true,
      requestSoundPermission: true,
    );

    await _notifications.initialize(
      const InitializationSettings(android: androidInit, iOS: iosInit),
    );

    // Create notification channels for Android
    await _createNotificationChannels();
  }

  Future<void> _createNotificationChannels() async {
    final channels = [
      AndroidNotificationChannel(
        'price_alerts',
        'Fiyat Alarmları',
        description: 'Fiyat seviyesi alarmları',
        importance: Importance.high,
        enableVibration: true,
        vibrationPattern: Int64List.fromList([0, 250, 250, 250]),
      ),
      AndroidNotificationChannel(
        'indicator_alerts',
        'İndikatör Alarmları',
        description: 'Teknik indikatör alarmları',
        importance: Importance.high,
        enableVibration: true,
        vibrationPattern: Int64List.fromList([0, 500, 200, 500]),
      ),
      AndroidNotificationChannel(
        'risk_alerts',
        'Risk Alarmları',
        description: 'Risk limiti alarmları',
        importance: Importance.max,
        enableVibration: true,
        vibrationPattern: Int64List.fromList([0, 1000, 500, 1000]),
      ),
      AndroidNotificationChannel(
        'system_alerts',
        'Sistem Alarmları',
        description: 'Bağlantı ve sistem alarmları',
        importance: Importance.max,
        enableVibration: true,
        vibrationPattern: Int64List.fromList([0, 1000, 500, 1000, 500, 1000]),
      ),
    ];

    for (final channel in channels) {
      await _notifications
          .resolvePlatformSpecificImplementation<
              AndroidFlutterLocalNotificationsPlugin>()
          ?.createNotificationChannel(channel);
    }
  }

  void _handlePriceUpdate(dynamic msg) {
    if (msg is! Map) return;
    if (msg['type'] != 'price_update') return;

    final symbol = msg['symbol'] as String?;
    final price = (msg['close'] as num?)?.toDouble();
    final open = (msg['open'] as num?)?.toDouble();
    final high = (msg['high'] as num?)?.toDouble();
    final low = (msg['low'] as num?)?.toDouble();
    final volume = (msg['volume'] as num?)?.toDouble();

    if (symbol == null || price == null) return;

    _checkAlarms(symbol, price, open, high, low, volume);
  }

  void _handleChartUpdate(ChartUpdate update) {
    if (update.symbol == null) return;
    if (update.point == null) return;

    final point = update.point!;
    _checkIndicatorAlarms(update.symbol!, point);
  }

  void _checkAlarms(String symbol, double price, double? open, double? high,
      double? low, double? volume) {
    final relevantAlarms = _alarms
        .where((a) =>
            a.symbol == symbol &&
            a.enabled &&
            !a.triggered &&
            (a.type == AlarmType.priceAbove ||
                a.type == AlarmType.priceBelow ||
                a.type == AlarmType.priceCrossUp ||
                a.type == AlarmType.priceCrossDown ||
                a.type == AlarmType.volumeSpike))
        .toList();

    for (final alarm in relevantAlarms) {
      bool shouldTrigger = false;
      String message = '';

      switch (alarm.type) {
        case AlarmType.priceAbove:
          if (alarm.condition == AlarmCondition.greaterThan &&
              price > alarm.targetValue) {
            shouldTrigger = true;
            message =
                '${alarm.symbol} fiyatı ${alarm.targetValue.toStringAsFixed(2)} seviyesini yukarı kırdı: ${price.toStringAsFixed(2)}';
          } else if (alarm.condition == AlarmCondition.crossesAbove) {
            // Would need previous price - simplified
            shouldTrigger = price > alarm.targetValue;
          }
          break;

        case AlarmType.priceBelow:
          if (alarm.condition == AlarmCondition.lessThan &&
              price < alarm.targetValue) {
            shouldTrigger = true;
            message =
                '${alarm.symbol} fiyatı ${alarm.targetValue.toStringAsFixed(2)} seviyesini aşağı kırdı: ${price.toStringAsFixed(2)}';
          }
          break;

        case AlarmType.priceCrossUp:
          shouldTrigger = price > alarm.targetValue;
          message =
              '${alarm.symbol} fiyatı ${alarm.targetValue.toStringAsFixed(2)} seviyesini yukarı yönlü kırdı';
          break;

        case AlarmType.priceCrossDown:
          shouldTrigger = price < alarm.targetValue;
          message =
              '${alarm.symbol} fiyatı ${alarm.targetValue.toStringAsFixed(2)} seviyesini aşağı yönlü kırdı';
          break;

        case AlarmType.volumeSpike:
          if (volume != null &&
              alarm.condition == AlarmCondition.percentChange) {
            // Would need average volume - simplified
            shouldTrigger = volume > alarm.targetValue;
            message =
                '${alarm.symbol} hacmi anormal seviyeye çıktı: ${volume.toStringAsFixed(0)}';
          }
          break;

        default:
      }

      if (shouldTrigger) {
        _triggerAlarm(alarm, message, price);
      }
    }
  }

  void _checkIndicatorAlarms(String symbol, ChartPoint point) {
    // Check RSI, MACD, Bollinger, etc. alarms
    // This would integrate with ChartService indicators
  }

  void _triggerAlarm(PriceAlarm alarm, String message, double currentPrice) {
    // Update alarm state
    final index = _alarms.indexWhere((a) => a.id == alarm.id);
    if (index >= 0) {
      _alarms[index] = alarm.copyWith(
        triggered: true,
        triggeredAt: DateTime.now(),
        metadata: {...alarm.metadata, 'triggerPrice': currentPrice},
      );
    }

    // Send event
    _eventController.add(AlarmEvent(
      type: AlarmEventType.triggered,
      alarm: _alarms[index],
      message: message,
    ));

    // Send notification
    _sendNotification(alarm, message);
  }

  Future<void> _sendNotification(PriceAlarm alarm, String message) async {
    final channelId = _getChannelId(alarm.type);

    final androidDetails = AndroidNotificationDetails(
      channelId,
      _getChannelName(alarm.type),
      channelDescription: _getChannelDescription(alarm.type),
      importance: Importance.high,
      priority: Priority.high,
      enableVibration: true,
      vibrationPattern: Int64List.fromList([0, 500, 200, 500]),
      color: alarm.severity.color,
      icon: '@mipmap/ic_launcher',
      largeIcon: DrawableResourceAndroidBitmap('@mipmap/ic_launcher'),
      styleInformation: BigTextStyleInformation(
        message,
        htmlFormatBigText: true,
        contentTitle: '${alarm.type.icon} ${alarm.type.label}: ${alarm.symbol}',
        summaryText: 'HSC Borsa Analiz',
      ),
      actions: [
        AndroidNotificationAction('view', 'Görüntüle',
            showsUserInterface: true),
        AndroidNotificationAction('dismiss', 'Kapat',
            showsUserInterface: false),
      ],
    );

    final iosDetails = DarwinNotificationDetails(
      presentAlert: true,
      presentBadge: true,
      presentSound: true,
      sound: 'default',
      badgeNumber: 1,
    );

    await _notifications.show(
      alarm.id.hashCode,
      '${alarm.type.icon} ${alarm.type.label}: ${alarm.symbol}',
      message,
      NotificationDetails(android: androidDetails, iOS: iosDetails),
      payload: jsonEncode({
        'type': 'alarm',
        'alarmId': alarm.id,
        'symbol': alarm.symbol,
      }),
    );
  }

  String _getChannelId(AlarmType type) {
    switch (type) {
      case AlarmType.priceAbove:
      case AlarmType.priceBelow:
      case AlarmType.priceCrossUp:
      case AlarmType.priceCrossDown:
        return 'price_alerts';
      case AlarmType.indicatorCross:
      case AlarmType.rsiOverbought:
      case AlarmType.rsiOversold:
      case AlarmType.macdCross:
      case AlarmType.bollingerTouch:
      case AlarmType.volumeSpike:
        return 'indicator_alerts';
      case AlarmType.riskLimit:
      case AlarmType.drawdownLimit:
        return 'risk_alerts';
      case AlarmType.connectionLost:
      case AlarmType.strategySignal:
        return 'system_alerts';
    }
  }

  String _getChannelName(AlarmType type) {
    switch (type) {
      case AlarmType.priceAbove:
      case AlarmType.priceBelow:
      case AlarmType.priceCrossUp:
      case AlarmType.priceCrossDown:
        return 'Fiyat Alarmları';
      case AlarmType.indicatorCross:
      case AlarmType.rsiOverbought:
      case AlarmType.rsiOversold:
      case AlarmType.macdCross:
      case AlarmType.bollingerTouch:
      case AlarmType.volumeSpike:
        return 'İndikatör Alarmları';
      case AlarmType.riskLimit:
      case AlarmType.drawdownLimit:
        return 'Risk Alarmları';
      case AlarmType.connectionLost:
      case AlarmType.strategySignal:
        return 'Sistem Alarmları';
    }
  }

  String _getChannelDescription(AlarmType type) {
    switch (type) {
      case AlarmType.priceAbove:
      case AlarmType.priceBelow:
      case AlarmType.priceCrossUp:
      case AlarmType.priceCrossDown:
        return 'Fiyat seviyesi alarmları';
      case AlarmType.indicatorCross:
      case AlarmType.rsiOverbought:
      case AlarmType.rsiOversold:
      case AlarmType.macdCross:
      case AlarmType.bollingerTouch:
      case AlarmType.volumeSpike:
        return 'Teknik indikatör alarmları';
      case AlarmType.riskLimit:
      case AlarmType.drawdownLimit:
        return 'Risk limiti alarmları';
      case AlarmType.connectionLost:
      case AlarmType.strategySignal:
        return 'Bağlantı ve sistem alarmları';
    }
  }

  // Public API
  Future<void> addAlarm(PriceAlarm alarm) async {
    _alarms.add(alarm);
    _eventController.add(AlarmEvent(type: AlarmEventType.added, alarm: alarm));
  }

  Future<void> removeAlarm(String alarmId) async {
    _alarms.removeWhere((a) => a.id == alarmId);
    _eventController.add(AlarmEvent(
        type: AlarmEventType.removed,
        alarm: PriceAlarm(
          id: alarmId,
          symbol: '',
          type: AlarmType.priceAbove,
          condition: AlarmCondition.greaterThan,
          targetValue: 0,
        )));
  }

  Future<void> updateAlarm(PriceAlarm alarm) async {
    final index = _alarms.indexWhere((a) => a.id == alarm.id);
    if (index >= 0) {
      _alarms[index] = alarm;
      _eventController
          .add(AlarmEvent(type: AlarmEventType.updated, alarm: alarm));
    }
  }

  Future<void> toggleAlarm(String alarmId, bool enabled) async {
    final index = _alarms.indexWhere((a) => a.id == alarmId);
    if (index >= 0) {
      _alarms[index] = _alarms[index].copyWith(enabled: enabled);
      _eventController
          .add(AlarmEvent(type: AlarmEventType.updated, alarm: _alarms[index]));
    }
  }

  Future<void> resetAlarm(String alarmId) async {
    final index = _alarms.indexWhere((a) => a.id == alarmId);
    if (index >= 0) {
      _alarms[index] =
          _alarms[index].copyWith(triggered: false, triggeredAt: null);
      _eventController
          .add(AlarmEvent(type: AlarmEventType.updated, alarm: _alarms[index]));
    }
  }

  List<PriceAlarm> getAlarmsForSymbol(String symbol) {
    return _alarms.where((a) => a.symbol == symbol).toList();
  }

  List<PriceAlarm> getTriggeredAlarms() {
    return _alarms.where((a) => a.triggered).toList();
  }

  List<PriceAlarm> getActiveAlarms() {
    return _alarms.where((a) => a.enabled && !a.triggered).toList();
  }

  void dispose() {
    _eventController.close();
  }
}

enum AlarmEventType { added, removed, updated, triggered }

class AlarmEvent {
  final AlarmEventType type;
  final PriceAlarm alarm;
  final String? message;

  AlarmEvent({required this.type, required this.alarm, this.message});
}
