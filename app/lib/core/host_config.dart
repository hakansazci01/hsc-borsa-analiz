// Çalışma anı PC IP / port ayarı (Meta ::DEV33).
// dart:io dosyası — native eklenti YOK (Windows/Android symlink sorunu yok).
// Kullanıcının girdiği TEK veri budur; emir/canlı işlem verisi YOK.
import 'dart:io';

const int kDefaultPort = 8010;

class HostConfig {
  final String host;
  final int port;

  HostConfig({required this.host, required this.port});

  String get baseUrl => 'http://$host:$port';
  String get wsUrl => 'ws://$host:$port/ws/seq';

  /// Kullanıcı girdisini temizler: http://, ws://, / sonu, port.
  static HostConfig parse(String input) {
    var s = input.trim();
    for (final p in ['http://', 'https://', 'ws://', 'wss://']) {
      if (s.toLowerCase().startsWith(p)) s = s.substring(p.length);
    }
    while (s.endsWith('/')) {
      s = s.substring(0, s.length - 1);
    }
    var host = s;
    var port = kDefaultPort;
    final idx = s.lastIndexOf(':');
    if (idx > 0 && idx < s.length - 1) {
      final maybePort = int.tryParse(s.substring(idx + 1));
      if (maybePort != null && maybePort > 0 && maybePort <= 65535) {
        host = s.substring(0, idx);
        port = maybePort;
      }
    }
    return HostConfig(host: host, port: port);
  }

  bool get valid => host.isNotEmpty &&
      !host.contains(RegExp(r'\s')) &&
      !host.contains('://') &&
      port > 0;

  static File get _file {
    final base = Platform.environment['HSC_DATA_DIR'] ?? Directory.current.path;
    return File('$base${Platform.pathSeparator}hsc_host.json');
  }

  static Future<HostConfig?> load() async {
    try {
      final f = _file;
      if (!f.existsSync()) return null;
      final raw = await f.readAsString();
      final host = raw.trim();
      if (host.isEmpty) return null;
      final cfg = parse(host);
      return cfg.valid ? cfg : null;
    } catch (_) {
      return null; // fail-closed: varsayılan derleme değeri kullanılır
    }
  }

  static Future<void> save(String input) async {
    final cfg = parse(input);
    if (!cfg.valid) throw ArgumentError('gecersiz_host');
    await _file.writeAsString('${cfg.host}:${cfg.port}');
  }
}
