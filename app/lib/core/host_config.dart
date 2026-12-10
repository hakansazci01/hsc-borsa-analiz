// Çalışma anı PC IP / port ayarı (Meta ::DEV33).
// dart:io dosyası — native eklenti YOK (Windows/Android symlink sorunu yok).
// Kullanıcının girdiği TEK veri budur; emir/canlı işlem verisi YOK.
//
// HTTPS desteği (hücresel erişim için): adres bir tünel URL'i ise
// `https://alan:443` saklanır; LAN'da `ip:8010` (http) korunur.
import 'dart:io';

import 'data_dir.dart';

const int kDefaultPort = 8010;

class HostConfig {
  final String host;
  final int port;
  final String scheme; // 'http' | 'https'

  HostConfig({required this.host, required this.port, this.scheme = 'http'});

  String get baseUrl => '$scheme://$host:$port';

  String get wsUrl => '${secure ? 'wss' : 'ws'}://$host:$port/ws/seq';

  /// Dosyada saklanan biçim: https için şema korunur, http için ip:port.
  String get authority =>
      scheme == 'https' ? 'https://$host:$port' : '$host:$port';

  bool get secure => scheme == 'https';

  /// Kullanıcı girdisini temizler: http://, ws://, / sonu, port, şema.
  static HostConfig parse(String input) {
    var s = input.trim();
    var scheme = 'http';
    for (final p in ['http://', 'https://', 'ws://', 'wss://']) {
      if (s.toLowerCase().startsWith(p)) {
        scheme =
            (p.startsWith('https') || p.startsWith('wss')) ? 'https' : 'http';
        s = s.substring(p.length);
      }
    }
    while (s.endsWith('/')) {
      s = s.substring(0, s.length - 1);
    }
    // Tünel alan adlarında yol olmaz; varsa yolu at.
    final slash = s.indexOf('/');
    if (slash > 0) s = s.substring(0, slash);
    var host = s;
    var port = scheme == 'https' ? 443 : kDefaultPort;
    final idx = s.lastIndexOf(':');
    if (idx > 0 && idx < s.length - 1) {
      final maybePort = int.tryParse(s.substring(idx + 1));
      if (maybePort != null && maybePort > 0 && maybePort <= 65535) {
        host = s.substring(0, idx);
        port = maybePort;
      }
    }
    return HostConfig(host: host, port: port, scheme: scheme);
  }

  bool get valid =>
      host.isNotEmpty &&
      !host.contains(RegExp(r'\s')) &&
      !host.contains('://') &&
      port > 0 &&
      port <= 65535;

  static Directory get _dir => appDataDir();

  static File get _file =>
      File('${_dir.path}${Platform.pathSeparator}hsc_host.json');

  static File get _uiFile =>
      File('${_dir.path}${Platform.pathSeparator}hsc_ui_host.json');

  /// API adresi (hücresel için tünel olabilir).
  static Future<HostConfig?> load() async {
    try {
      final f = _file;
      if (!f.existsSync()) return null;
      final host = (await f.readAsString()).trim();
      if (host.isEmpty) return null;
      final cfg = parse(host);
      return cfg.valid ? cfg : null;
    } catch (_) {
      return null; // fail-closed: varsayılan derleme değeri kullanılır
    }
  }

  /// Web arayüzü adresi (isteğe bağlı; yoksa LAN varsayılanı kullanılır).
  static Future<HostConfig?> loadUi() async {
    try {
      final f = _uiFile;
      if (!f.existsSync()) return null;
      final host = (await f.readAsString()).trim();
      if (host.isEmpty) return null;
      final cfg = parse(host);
      return cfg.valid ? cfg : null;
    } catch (_) {
      return null;
    }
  }

  static Future<void> save(String input) async {
    final cfg = parse(input);
    if (!cfg.valid) throw ArgumentError('gecersiz_host');
    await _file.writeAsString(cfg.authority);
  }

  static Future<void> saveUi(String input) async {
    final s = input.trim();
    if (s.isEmpty) {
      try {
        if (_uiFile.existsSync()) await _uiFile.delete();
      } catch (_) {}
      return;
    }
    final cfg = parse(s);
    if (!cfg.valid) throw ArgumentError('gecersiz_ui_host');
    await _uiFile.writeAsString(cfg.authority);
  }
}
