// P0-66 — Mobil emir onayı + acil durdurma istemcisi.
// Token HscHttpOverrides (X-HSC-Token başlığı) ile eklenir; eksikse istek 401 döner.
import 'dart:convert';
import 'dart:io';

import 'api_base.dart';
import 'hsc_token.dart';

class MobilOnaySonuc {
  final bool ok;
  final int status;
  final String mesaj;
  final Map<String, dynamic> data;
  const MobilOnaySonuc(
      {required this.ok,
      required this.status,
      required this.mesaj,
      required this.data});
}

class MobilOnayClient {
  final String host;
  final HttpClient Function()? httpFactory;

  MobilOnayClient(this.host, {this.httpFactory});

  Future<MobilOnaySonuc> _istek(String method, String path,
      {Map<String, dynamic>? body}) async {
    final c = (httpFactory ?? HttpClient.new)();
    try {
      final uri = Uri.parse('${apiBase(host)}$path');
      final req = await c.openUrl(method, uri);
      req.headers.contentType = ContentType.json;
      final t = HscToken.value;
      if (t != null && t.isNotEmpty) req.headers.set('X-HSC-Token', t);
      if (body != null) req.write(jsonEncode(body));
      final resp = await req.close().timeout(const Duration(seconds: 10));
      final txt = await utf8.decoder.bind(resp).join();
      Map<String, dynamic> data = {};
      try {
        final d = jsonDecode(txt);
        if (d is Map<String, dynamic>) data = d;
      } catch (_) {}
      final neden = '${data['reason'] ?? data['detail'] ?? ''}';
      final ok = resp.statusCode == 200 && data['ok'] == true;
      String mesaj;
      if (ok) {
        mesaj = 'Tamam';
      } else if (resp.statusCode == 403 && neden == 'ozellik_kapali') {
        mesaj = 'Özellik kapalı (config.yaml mobile_actions.enabled=false).';
      } else if (resp.statusCode == 401) {
        mesaj = 'Oturum gerekli: lütfen tekrar giriş yapın (401).';
      } else if (resp.statusCode == 403) {
        mesaj = 'Yetki yok (403): $neden';
      } else {
        mesaj = 'İstek başarısız (HTTP ${resp.statusCode}): '
            '${neden.isEmpty ? 'bilinmeyen hata' : neden}';
      }
      return MobilOnaySonuc(
          ok: ok, status: resp.statusCode, mesaj: mesaj, data: data);
    } catch (e) {
      return MobilOnaySonuc(
          ok: false,
          status: 0,
          mesaj: 'Bağlantı hatası: istek gönderilemedi ($e)',
          data: const {});
    } finally {
      try {
        c.close(force: true);
      } catch (_) {}
    }
  }

  Future<MobilOnaySonuc> list() => _istek('GET', '/mobile/onaylar');
  Future<MobilOnaySonuc> approve(String id) =>
      _istek('POST', '/mobile/onaylar/$id/onayla');
  Future<MobilOnaySonuc> reject(String id) =>
      _istek('POST', '/mobile/onaylar/$id/reddet');
  Future<MobilOnaySonuc> killSwitch() =>
      _istek('POST', '/mobile/actions/kill-switch');
}
