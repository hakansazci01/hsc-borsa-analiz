// ::DEV93 — kullanıcı adı/şifre ile giriş, imzalı oturum anahtarı.
// Şifre yalnızca POST gövdesinde gider, saklanmaz; gerçek emir YOK, NO-GO.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';
import 'hsc_token.dart';

import 'data_dir.dart';

class MobileAuthClient {
  final String host;
  MobileAuthClient(this.host);

  Future<Map<String, dynamic>?> login(String username, String password) async {
    try {
      final req =
          await HttpClient().postUrl(Uri.parse('${apiBase(host)}/auth/login'));
      req.headers.contentType = ContentType.json;
      req.write(jsonEncode({'username': username, 'password': password}));
      final resp = await req.close().timeout(const Duration(seconds: 8));
      final body = await utf8.decoder.bind(resp).join();
      final data = jsonDecode(body);
      return data is Map<String, dynamic> ? data : null;
    } catch (_) {
      return null; // fail-closed
    }
  }

  Future<bool> verify(String token) async {
    try {
      final req = await HttpClient()
          .getUrl(Uri.parse('${apiBase(host)}/auth/verify?token=$token'));
      final resp = await req.close().timeout(const Duration(seconds: 8));
      final data = jsonDecode(await utf8.decoder.bind(resp).join());
      return resp.statusCode == 200 &&
          data is Map &&
          data['ok'] == true &&
          data['verdict'] == 'NO-GO';
    } catch (_) {
      return false;
    }
  }
}

class MobileAuthStore {
  static File _file({String? dir}) {
    if (dir != null && dir.isNotEmpty) {
      return File('$dir${Platform.pathSeparator}hsc_mobile_token');
    }
    return appDataFile('hsc_mobile_token');
  }

  static Future<String?> load({String? dir}) async {
    try {
      final v = (await _file(dir: dir).readAsString()).trim();
      HscToken.value = v.isNotEmpty ? v : null;
      return v.isNotEmpty ? v : null;
    } catch (_) {
      HscToken.value = null;
      return null;
    }
  }

  static Future<void> save(String token, {String? dir}) async {
    // ::DEV — token'i önce belleğe yaz: dosyaya yazma (izin/disk) başarısız
    // olsa bile WS/HTTP token'sız kalmasın (aksi halde giriş sonrası
    // WebSocket 403 "YENİDEN_DENENİYOR" döngüsüne giriyordu).
    HscToken.value = token;
    try {
      final f = _file(dir: dir);
      await f.parent.create(recursive: true);
      await f.writeAsString(token);
    } catch (_) {
      // dosya kalıcılığı başarısız — bellek token'i yine de geçerli
    }
  }

  static Future<void> clear({String? dir}) async {
    HscToken.value = null;
    try {
      final f = _file(dir: dir);
      if (f.existsSync()) await f.delete();
    } catch (_) {}
  }
}
