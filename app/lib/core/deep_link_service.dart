// HSC Borsa Analiz - Deep Link Service
// Handles custom URL schemes (hsc://) and universal links
import 'dart:async';

import 'package:app_links/app_links.dart';
import 'package:flutter/foundation.dart';

import 'ws_client.dart';
import 'host_config.dart';

class DeepLinkService {
  static final DeepLinkService _instance = DeepLinkService._internal();
  factory DeepLinkService() => _instance;
  DeepLinkService._internal();

  static const String _scheme = 'hsc';
  static const String _host = 'borsa';

  StreamSubscription? _sub;
  final AppLinks _links = AppLinks();
  WsClient? _wsClient;
  bool _initialized = false;

  Future<void> initialize({required WsClient wsClient}) async {
    if (_initialized) return;
    _wsClient = wsClient;

    // Handle initial link (app launched via deep link)
    try {
      final initialLink = await _links.getInitialLink();
      if (initialLink != null) {
        _handleLink(initialLink.toString());
      }
    } catch (e) {
      debugPrint('Deep link initial error: $e');
    }

    // Handle incoming links while app is running
    _sub = _links.uriLinkStream.listen((Uri? uri) {
      if (uri != null) {
        _handleLink(uri.toString());
      }
    }, onError: (err) {
      debugPrint('Deep link stream error: $err');
    });

    _initialized = true;
  }

  void _handleLink(String link) {
    debugPrint('Deep link received: $link');
    final uri = Uri.parse(link);

    // Validate scheme
    if (uri.scheme != _scheme) return;

    // Parse path and query parameters
    final path = uri.path;
    final queryParams = uri.queryParameters;

    switch (path) {
      case '/connect':
        _handleConnect(queryParams);
        break;
      case '/alert':
        _handleAlert(queryParams);
        break;
      case '/decision':
        _handleDecision(queryParams);
        break;
      case '/portfolio':
        _handlePortfolio(queryParams);
        break;
      case '/settings':
        _handleSettings(queryParams);
        break;
      case '/install':
        _handleInstall(queryParams);
        break;
      default:
        debugPrint('Unknown deep link path: $path');
    }
  }

  Future<void> _handleConnect(Map<String, String> params) async {
    final host = params['host'] ?? '';
    final port = params['port'] ?? '8010';
    final scheme = (params['scheme'] ?? 'http').toLowerCase() == 'https'
        ? 'https'
        : 'http';
    final autoConnect = params['auto'] == 'true';

    if (host.isNotEmpty) {
      // Adresi KALICI yapılandır: uygulama yeniden açıldığında da geçerli.
      // (Dokunma enjeksiyonu kısıtlı cihazlarda/QR akışında tek yol.)
      try {
        await HostConfig.save(scheme == 'https' ? 'https://$host:$port' : '$host:$port');
      } catch (_) {}
      final ui = params['ui'] ?? '';
      if (ui.isNotEmpty) {
        try {
          await HostConfig.saveUi(ui);
        } catch (_) {}
      }
      _wsClient?.send({
        'type': 'command',
        'action': 'connect_host',
        'payload': {
          'host': host,
          'port': int.tryParse(port) ?? 8010,
          'auto': autoConnect
        },
        'device': _wsClient?.device ?? 'mobil',
      });
    }
  }

  void _handleAlert(Map<String, String> params) {
    final symbol = params['symbol'] ?? '';
    final price = params['price'] ?? '';
    final condition =
        params['condition'] ?? ''; // above, below, cross_up, cross_down

    _wsClient?.send({
      'type': 'command',
      'action': 'create_alert',
      'payload': {'symbol': symbol, 'price': price, 'condition': condition},
      'device': _wsClient?.device ?? 'mobil',
    });
  }

  void _handleDecision(Map<String, String> params) {
    final target = params['target'] ?? 'decisions';
    _wsClient?.send({
      'type': 'command',
      'action': 'focus_page',
      'payload': {'target': target},
      'device': _wsClient?.device ?? 'mobil',
    });
  }

  void _handlePortfolio(Map<String, String> params) {
    _wsClient?.send({
      'type': 'command',
      'action': 'focus_page',
      'payload': {'target': 'portfolio'},
      'device': _wsClient?.device ?? 'mobil',
    });
  }

  void _handleSettings(Map<String, String> params) {
    final section = params['section'] ?? 'general';
    _wsClient?.send({
      'type': 'command',
      'action': 'focus_page',
      'payload': {'target': 'settings', 'section': section},
      'device': _wsClient?.device ?? 'mobil',
    });
  }

  void _handleInstall(Map<String, String> params) {
    _wsClient?.send({
      'type': 'command',
      'action': 'focus_page',
      'payload': {'target': 'install'},
      'device': _wsClient?.device ?? 'mobil',
    });
  }

  // Generate deep link URLs
  static String generateConnectLink(
      {required String host,
      int port = 8010,
      bool auto = false,
      String scheme = 'http',
      String ui = ''}) {
    final ek = scheme == 'https' ? '&scheme=https' : '';
    final uiEk = ui.isNotEmpty ? '&ui=${Uri.encodeComponent(ui)}' : '';
    return '$_scheme://$_host/connect?host=$host&port=$port&auto=$auto$ek$uiEk';
  }

  static String generateAlertLink(
      {required String symbol,
      required String price,
      required String condition}) {
    return '$_scheme://$_host/alert?symbol=$symbol&price=$price&condition=$condition';
  }

  static String generateDecisionLink({String target = 'decisions'}) {
    return '$_scheme://$_host/decision?target=$target';
  }

  static String generatePortfolioLink() {
    return '$_scheme://$_host/portfolio';
  }

  static String generateSettingsLink({String section = 'general'}) {
    return '$_scheme://$_host/settings?section=$section';
  }

  static String generateInstallLink() {
    return '$_scheme://$_host/install';
  }

  void dispose() {
    _sub?.cancel();
    _initialized = false;
  }
}
