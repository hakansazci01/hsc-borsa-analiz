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

  /// Şifresiz HTTP mi (https değil)? LAN'da olağan, hücresel/tünelde riskli.
  bool get guvensizHttp => !secure;

  /// Kullanıcıya gösterilecek Türkçe güvenlik uyarısı; https ise null.
  String? get guvenlikUyarisi => guvensizHttp
      ? 'Şifresiz HTTP bağlantısı: aynı Wi-Fi dışında kullanmayın. '
          'Hücresel/tünel erişimi için https:// adresi girin.'
      : null;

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

  static File get _yedekFile =>
      File('${_dir.path}${Platform.pathSeparator}hsc_host_yedek.json');

  static File get _yedekUiFile =>
      File('${_dir.path}${Platform.pathSeparator}hsc_ui_host_yedek.json');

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
      // Kullanıcı UI alanını boş bıraktı: MEVCUT kaydı SİLME. Aksi halde
      // sadece API adresini güncelleyen kullanıcının panel (tünel) kaydı
      // silinir ve FullUi LAN'a (http://PC:8501) düşer -> boş ekran.
      return;
    }
    final cfg = parse(s);
    if (!cfg.valid) throw ArgumentError('gecersiz_ui_host');
    await _uiFile.writeAsString(cfg.authority);
  }

  // ---- Yedek adres: USB yoksa genel tünel gibi ikinci bir yol ----

  static Future<HostConfig?> _oku(File f) async {
    try {
      if (!f.existsSync()) return null;
      final host = (await f.readAsString()).trim();
      if (host.isEmpty) return null;
      final cfg = parse(host);
      return cfg.valid ? cfg : null;
    } catch (_) {
      return null;
    }
  }

  static Future<HostConfig?> loadYedek() => _oku(_yedekFile);

  static Future<HostConfig?> loadYedekUi() => _oku(_yedekUiFile);

  static Future<void> saveYedek(String input) async {
    final cfg = parse(input);
    if (!cfg.valid) throw ArgumentError('gecersiz_host');
    await _yedekFile.writeAsString(cfg.authority);
  }

  static Future<void> saveYedekUi(String input) async {
    final cfg = parse(input);
    if (!cfg.valid) throw ArgumentError('gecersiz_ui_host');
    await _yedekUiFile.writeAsString(cfg.authority);
  }

  /// /health ucu 2 sn içinde yanıt veriyor mu (küçük, zararsız kontrol).
  static Future<bool> erisilebilir(HostConfig cfg) async {
    HttpClient? c;
    try {
      c = HttpClient()..connectionTimeout = const Duration(seconds: 2);
      final uri = Uri.parse('${cfg.scheme}://${cfg.host}:${cfg.port}/health');
      final istek = await c.getUrl(uri).timeout(const Duration(seconds: 2));
      final yanit = await istek.close().timeout(const Duration(seconds: 2));
      await yanit.drain<void>();
      return yanit.statusCode == 200;
    } catch (_) {
      return false;
    } finally {
      c?.close(force: true);
    }
  }

  /// Birincil erişilemezse yedeği dener; ikisi de erişilemezse birincil
  /// döner (fail-closed: kullanıcı yine kayıtlı adresi görür).
  static Future<HostConfig?> secEnIyi(
    HostConfig? birinci,
    HostConfig? yedek, {
    Future<bool> Function(HostConfig)? kontrol,
  }) async {
    final dene = kontrol ?? erisilebilir;
    if (birinci != null) {
      try {
        if (await dene(birinci).timeout(const Duration(seconds: 3))) {
          return birinci;
        }
      } catch (_) {}
    }
    if (yedek != null) {
      try {
        if (await dene(yedek).timeout(const Duration(seconds: 3))) {
          return yedek;
        }
      } catch (_) {}
    }
    return birinci ?? yedek;
  }
}
