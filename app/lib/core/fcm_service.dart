// HSC Borsa Analiz - FCM Push Notification Service
// Handles Firebase Cloud Messaging and local notifications
import 'dart:async';
import 'dart:convert';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'ws_client.dart';

/// FCM message handler for background/terminated states
@pragma('vm:entry-point')
Future<void> _firebaseMessagingBackgroundHandler(RemoteMessage message) async {
  try {
    await Firebase.initializeApp();
  } catch (_) {
    return;
  }
  // Background handling - just log for now
  debugPrint('FCM Background: ${message.messageId}');
}

class FCMService {
  static final FCMService _instance = FCMService._internal();
  factory FCMService() => _instance;
  FCMService._internal();

  // Firebase.initializeApp() tamamlanmadan erişilmemeli -> geç (lazy) erişim.
  FirebaseMessaging get _messaging => FirebaseMessaging.instance;
  final FlutterLocalNotificationsPlugin _localNotifications =
      FlutterLocalNotificationsPlugin();
  final MethodChannel _fcmChannel =
      const MethodChannel('com.example.hsc_borsa_analiz/fcm');

  bool _initialized = false;
  String? _fcmToken;
  WsClient? _wsClient;

  Future<void> initialize({required WsClient wsClient}) async {
    if (_initialized) return;

    _wsClient = wsClient;

    try {
      // Initialize Firebase
      await Firebase.initializeApp();

      // Set background handler
      FirebaseMessaging.onBackgroundMessage(
          _firebaseMessagingBackgroundHandler);

      // Request permissions
      await _requestPermissions();

      // Get FCM token
      _fcmToken = await _messaging.getToken();
      debugPrint('FCM Token: $_fcmToken');
      if (_fcmToken != null) {
        // İlk token'ı da sunucuya bildir (yalnız yenilemeyi beklemek eksikti).
        _sendTokenToServer(_fcmToken!);
      }

      // Listen for token refresh
      _messaging.onTokenRefresh.listen((token) {
        _fcmToken = token;
        debugPrint('FCM Token Refreshed: $token');
        _sendTokenToServer(token);
      });

      // Setup local notifications
      await _setupLocalNotifications();

      // Handle foreground messages
      FirebaseMessaging.onMessage.listen(_handleForegroundMessage);

      // Handle notification taps when app is in background
      FirebaseMessaging.onMessageOpenedApp.listen(_handleNotificationTap);

      // Handle notification tap when app is terminated
      final initialMessage = await _messaging.getInitialMessage();
      if (initialMessage != null) {
        _handleNotificationTap(initialMessage);
      }

      // Listen for MethodChannel calls from native
      _fcmChannel.setMethodCallHandler(_handleMethodCall);

      _initialized = true;
      debugPrint('FCM Service initialized');
    } catch (e) {
      // Bildirimler opsiyonel: Firebase yapilandirmasi yoksa (orn.
      // google-services.json olmadan derlenen APK) uygulama yine acilmali.
      debugPrint('FCM initialize atlandi: $e');
    }
  }

  Future<void> _requestPermissions() async {
    // iOS permissions
    await _messaging.requestPermission(
      alert: true,
      badge: true,
      sound: true,
      provisional: false,
    );

    // Android 13+ notification permission
    if (defaultTargetPlatform == TargetPlatform.android) {
      final androidPlugin =
          _localNotifications.resolvePlatformSpecificImplementation<
              AndroidFlutterLocalNotificationsPlugin>();
      await androidPlugin?.requestNotificationsPermission();
    }
  }

  Future<void> _setupLocalNotifications() async {
    const androidInit = AndroidInitializationSettings('@mipmap/ic_launcher');
    const iosInit = DarwinInitializationSettings(
      requestAlertPermission: true,
      requestBadgePermission: true,
      requestSoundPermission: true,
    );

    await _localNotifications.initialize(
      const InitializationSettings(android: androidInit, iOS: iosInit),
      onDidReceiveNotificationResponse: _onNotificationTap,
    );

    // Create notification channels for Android
    final channel = AndroidNotificationChannel(
      'hsc_notifications',
      'HSC Borsa Bildirimleri',
      description: 'Fiyat alarmları, bağlantı durumu ve risk uyarıları',
      importance: Importance.high,
      enableVibration: true,
      vibrationPattern: Int64List.fromList([0, 250, 250, 250]),
    );
    await _localNotifications
        .resolvePlatformSpecificImplementation<
            AndroidFlutterLocalNotificationsPlugin>()
        ?.createNotificationChannel(channel);

    // Price alert channel
    final priceAlertChannel = AndroidNotificationChannel(
      'price_alerts',
      'Fiyat Alarmları',
      description: 'Seviye geçiş ve fiyat alarm bildirimleri',
      importance: Importance.high,
      enableVibration: true,
      vibrationPattern: Int64List.fromList([0, 500, 200, 500]),
    );
    await _localNotifications
        .resolvePlatformSpecificImplementation<
            AndroidFlutterLocalNotificationsPlugin>()
        ?.createNotificationChannel(priceAlertChannel);

    // Connection channel
    final connectionChannel = AndroidNotificationChannel(
      'connection_status',
      'Bağlantı Durumu',
      description: 'Backend bağlantı kopma/yeniden bağlanma bildirimleri',
      importance: Importance.max,
      enableVibration: true,
      vibrationPattern: Int64List.fromList([0, 1000, 500, 1000]),
    );
    await _localNotifications
        .resolvePlatformSpecificImplementation<
            AndroidFlutterLocalNotificationsPlugin>()
        ?.createNotificationChannel(connectionChannel);

    // Risk alert channel
    final riskChannel = AndroidNotificationChannel(
      'risk_alerts',
      'Risk Uyarıları',
      description: 'Portföy risk limiti aşımları ve GO/NO-GO uyarıları',
      importance: Importance.high,
      enableVibration: true,
      vibrationPattern: Int64List.fromList([0, 500, 200, 500, 200, 500]),
    );
    await _localNotifications
        .resolvePlatformSpecificImplementation<
            AndroidFlutterLocalNotificationsPlugin>()
        ?.createNotificationChannel(riskChannel);
  }

  void _handleForegroundMessage(RemoteMessage message) {
    debugPrint(
        'FCM Foreground: ${message.notification?.title} - ${message.notification?.body}');
    debugPrint('FCM Data: ${message.data}');

    final data = message.data;
    final type = data['type'] ?? 'general';

    // Show local notification for foreground messages
    _showLocalNotification(message, type);
  }

  void _handleNotificationTap(RemoteMessage message) {
    debugPrint('FCM Tap: ${message.data}');
    final data = message.data;
    final targetPage = data['target_page'] ?? 'overview';

    // Navigate to target page via WS focus_page command
    _wsClient?.send({
      'type': 'command',
      'action': 'focus_page',
      'payload': {'target': targetPage},
      'device': _wsClient?.device ?? 'mobil',
    });
  }

  void _onNotificationTap(NotificationResponse response) {
    debugPrint('Local Notification Tap: ${response.payload}');
    if (response.payload != null) {
      final data = jsonDecode(response.payload!);
      final targetPage = data['target_page'] ?? 'overview';
      _wsClient?.send({
        'type': 'command',
        'action': 'focus_page',
        'payload': {'target': targetPage},
        'device': _wsClient?.device ?? 'mobil',
      });
    }
  }

  Future<void> _showLocalNotification(
      RemoteMessage message, String type) async {
    final notification = message.notification;
    if (notification == null) return;

    final data = message.data;
    final targetPage = data['target_page'] ?? 'overview';
    final payload = jsonEncode({'target_page': targetPage, ...data});

    AndroidNotificationDetails? androidDetails;
    String channelId = 'hsc_notifications';

    switch (type) {
      case 'price_alert':
        channelId = 'price_alerts';
        androidDetails = AndroidNotificationDetails(
          channelId,
          'Fiyat Alarmları',
          channelDescription: 'Seviye geçiş ve fiyat alarm bildirimleri',
          importance: Importance.high,
          priority: Priority.high,
          enableVibration: true,
          vibrationPattern: Int64List.fromList([0, 500, 200, 500]),
          icon: '@mipmap/ic_launcher',
          color: const Color(0xFF009688),
          largeIcon: const DrawableResourceAndroidBitmap('@mipmap/ic_launcher'),
          styleInformation: BigTextStyleInformation(
            '${notification.title}\n${notification.body}\n\nFiyat: ${data['price']}\nDeğişim: ${data['change_pct']}%',
          ),
        );
        break;
      case 'connection_lost':
        channelId = 'connection_status';
        androidDetails = AndroidNotificationDetails(
          channelId,
          'Bağlantı Durumu',
          channelDescription:
              'Backend bağlantı kopma/yeniden bağlanma bildirimleri',
          importance: Importance.max,
          priority: Priority.max,
          enableVibration: true,
          vibrationPattern: Int64List.fromList([0, 1000, 500, 1000]),
          icon: '@mipmap/ic_launcher',
          color: const Color(0xFFF44336),
          styleInformation: BigTextStyleInformation(
            'HSC Borsa Analiz backend bağlantısı kesildi.\nLütfen Wi-Fi ve PC durumunu kontrol edin.',
          ),
        );
        break;
      case 'decision_made':
        androidDetails = AndroidNotificationDetails(
          channelId,
          'HSC Borsa Bildirimleri',
          channelDescription:
              'Fiyat alarmları, bağlantı durumu ve risk uyarıları',
          importance: Importance.high,
          priority: Priority.high,
          enableVibration: true,
          vibrationPattern: Int64List.fromList([0, 300, 100, 300]),
          icon: '@mipmap/ic_launcher',
          color: data['action'] == 'BUY'
              ? const Color(0xFF4CAF50)
              : const Color(0xFFF44336),
          styleInformation: BigTextStyleInformation(
            '${notification.title}\n${notification.body}\n\nSembol: ${data['symbol']}\nEylem: ${data['action']}\nNET: ₺${data['net']}',
          ),
        );
        break;
      case 'risk_alert':
        channelId = 'risk_alerts';
        androidDetails = AndroidNotificationDetails(
          channelId,
          'Risk Uyarıları',
          channelDescription:
              'Portföy risk limiti aşımları ve GO/NO-GO uyarıları',
          importance: Importance.high,
          priority: Priority.high,
          enableVibration: true,
          vibrationPattern: Int64List.fromList([0, 500, 200, 500, 200, 500]),
          icon: '@mipmap/ic_launcher',
          color: const Color(0xFFF44336),
          styleInformation: BigTextStyleInformation(
            '${notification.title}\n${notification.body}\n\nTip: ${data['risk_type']}\nMevcut: ${data['value']}\nLimit: ${data['limit']}',
          ),
        );
        break;
      default:
        androidDetails = AndroidNotificationDetails(
          channelId,
          'HSC Borsa Bildirimleri',
          channelDescription:
              'Fiyat alarmları, bağlantı durumu ve risk uyarıları',
          importance: Importance.high,
          priority: Priority.high,
          enableVibration: true,
          icon: '@mipmap/ic_launcher',
        );
    }

    await _localNotifications.show(
      message.messageId?.hashCode ?? DateTime.now().millisecondsSinceEpoch,
      notification.title,
      notification.body,
      NotificationDetails(
        android: androidDetails,
        iOS: const DarwinNotificationDetails(
          presentAlert: true,
          presentBadge: true,
          presentSound: true,
        ),
      ),
      payload: payload,
    );
  }

  Future<dynamic> _handleMethodCall(MethodCall call) async {
    switch (call.method) {
      case 'onTokenRefresh':
        final token = call.arguments as String;
        _fcmToken = token;
        await _sendTokenToServer(token);
        break;
    }
  }

  Timer? _pendingTimer;
  bool _kapali = false;

  /// Ekran kapanınca bekleyen yeniden denemeleri durdur (kaynak sızıntısı yok).
  void durdur() {
    _kapali = true;
    _pendingTimer?.cancel();
    _pendingTimer = null;
  }

  Future<void> _gonder(String token) async {
    await _wsClient?.send({
      'type': 'command',
      'action': 'fcm_token',
      'payload': {'token': token},
      'device': _wsClient?.device ?? 'mobil',
    });
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove('pending_fcm_token');
  }

  Future<void> _sendTokenToServer(String token) async {
    if (_kapali) return;
    if (_wsClient?.connected == true) {
      await _gonder(token);
      return;
    }
    // WS henüz hazır değil: sakla ve bağlantı kurulunca gönder (2 dk dene).
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('pending_fcm_token', token);
    _pendingTimer?.cancel();
    var deneme = 0;
    _pendingTimer = Timer.periodic(const Duration(seconds: 5), (t) async {
      deneme++;
      if (_kapali) {
        t.cancel();
        return;
      }
      if (_wsClient?.connected == true) {
        t.cancel();
        await _gonder(token);
      } else if (deneme >= 24) {
        t.cancel();
      }
    });
  }

  // Public method to send test notification
  Future<void> sendTestNotification({
    required String title,
    required String body,
    String type = 'general',
    Map<String, String>? data,
  }) async {
    await _showLocalNotification(
      RemoteMessage(
        messageId: DateTime.now().millisecondsSinceEpoch.toString(),
        notification: RemoteNotification(title: title, body: body),
        data: data ?? {},
      ),
      type,
    );
  }

  // Subscribe to topic
  Future<void> subscribeToTopic(String topic) async {
    await _messaging.subscribeToTopic(topic);
  }

  // Unsubscribe from topic
  Future<void> unsubscribeFromTopic(String topic) async {
    await _messaging.unsubscribeFromTopic(topic);
  }

  String? get token => _fcmToken;
  bool get isInitialized => _initialized;
}
