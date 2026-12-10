// Güvenli kurulum köprüsü (Meta ::DEV47) — SMS API anahtarı YOK, son onay kullanıcıda.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

import 'package:flutter/services.dart';

/// SMS uygulamasına devir — native MethodChannel (ek plugin YOK, anahtar YOK).
class SmsHandoff {
  static const MethodChannel _channel =
      MethodChannel('com.example.hsc_borsa_analiz/sms');

  static Future<bool> open(String smsUri) async {
    if (!smsUri.startsWith('sms:')) return false;
    try {
      final r = await _channel.invokeMethod<bool>('openSms', {'uri': smsUri});
      return r == true;
    } catch (_) {
      return false; // fail-closed: desteklenmeyen platform / cihaz
    }
  }
}

class InstallLink {
  final String url;
  final String smsUri;
  final String token;
  final String phone;
  final String target;
  final int expiresIn;
  final String sha256;
  final List<String> steps;

  InstallLink(
      {required this.url,
      required this.smsUri,
      required this.token,
      required this.phone,
      required this.target,
      required this.expiresIn,
      required this.sha256,
      required this.steps});

  factory InstallLink.fromJson(Map<String, dynamic> j) {
    final s = j['steps'];
    return InstallLink(
      url: (j['url'] ?? '').toString(),
      smsUri: (j['sms_uri'] ?? '').toString(),
      token: (j['token'] ?? '').toString(),
      phone: (j['phone'] ?? '').toString(),
      target: (j['target'] ?? '').toString(),
      expiresIn: (j['expires_in'] as num?)?.toInt() ?? 0,
      sha256: (j['sha256'] ?? '').toString(),
      steps: s is List ? s.map((e) => e.toString()).toList() : <String>[],
    );
  }
}

/// Kurulum köprüsü durum takibi (Meta ::DEV49) — salt okunur, GO vermez.
class InstallStatus {
  final int active;
  final int used;
  final int expired;
  final int total;

  InstallStatus(
      {required this.active,
      required this.used,
      required this.expired,
      required this.total});

  factory InstallStatus.fromJson(Map<String, dynamic> j) {
    final c = j['counts'];
    return InstallStatus(
      active: c is Map ? (c['geçerli'] as num?)?.toInt() ?? 0 : 0,
      used: c is Map ? (c['kullanıldı'] as num?)?.toInt() ?? 0 : 0,
      expired: c is Map ? (c['süresi doldu'] as num?)?.toInt() ?? 0 : 0,
      total: (j['total'] as num?)?.toInt() ?? 0,
    );
  }
}

class InstallBridgeClient {
  final String host;
  InstallBridgeClient(this.host);

  Future<InstallStatus?> fetchStatus() async {
    try {
      final req = await HttpClient()
          .getUrl(Uri.parse('${apiBase(host)}/install/status?limit=5'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final data = jsonDecode(await utf8.decoder.bind(resp).join());
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      if (data['verdict'] != 'NO-GO' || data['auto_run'] == true) return null;
      return InstallStatus.fromJson(data);
    } catch (_) {
      return null; // fail-closed
    }
  }

  Future<InstallLink?> create(
      {required String target, required String phone, int ttl = 600}) async {
    try {
      final req = await HttpClient()
          .postUrl(Uri.parse('${apiBase(host)}/install/link'));
      req.headers.contentType = ContentType.json;
      req.write(jsonEncode(
          {'target': target, 'phone': phone, 'ttl_sec': ttl, 'port': 8010}));
      final resp = await req.close();
      final data = jsonDecode(await utf8.decoder.bind(resp).join());
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      if (data['verdict'] != 'NO-GO' || data['auto_run'] == true) return null;
      if (data['requires_user_consent'] != true) return null;
      return InstallLink.fromJson(data);
    } catch (_) {
      return null; // fail-closed
    }
  }
}
