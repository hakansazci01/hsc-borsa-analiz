// Parametre sürümleri (Meta ::DEV23) — kağıt üstü, canlı YOK, NO-GO.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class ParamVersion {
  final int version;
  final String sha256;
  final String at;
  final int? rolledBackFrom;

  ParamVersion(
      {required this.version,
      required this.sha256,
      required this.at,
      required this.rolledBackFrom});

  factory ParamVersion.fromJson(Map<String, dynamic> j) => ParamVersion(
        version: (j['version'] as num?)?.toInt() ?? 0,
        sha256: (j['sha256'] ?? '').toString(),
        at: (j['at'] ?? '').toString(),
        rolledBackFrom: j['rolled_back_from'] is num
            ? (j['rolled_back_from'] as num).toInt()
            : null,
      );
}

class ParamClient {
  final String host;
  ParamClient(this.host);

  Future<List<ParamVersion>> fetch() async {
    try {
      final req = await HttpClient()
          .getUrl(Uri.parse('${apiBase(host)}/params/versions?limit=10'));
      final resp = await req.close();
      if (resp.statusCode != 200) return [];
      final body = await utf8.decoder.bind(resp).join();
      final data = jsonDecode(body);
      if (data is! Map<String, dynamic> || data['ok'] != true) return [];
      final rows = data['versions'];
      if (rows is! List) return [];
      return rows
          .whereType<Map>()
          .map((m) => ParamVersion.fromJson(Map<String, dynamic>.from(m)))
          .toList();
    } catch (_) {
      return []; // fail-closed
    }
  }

  Future<bool> rollback(int version) async {
    try {
      final req = await HttpClient()
          .postUrl(Uri.parse('${apiBase(host)}/params/rollback/$version'));
      final resp = await req.close();
      return resp.statusCode == 200;
    } catch (_) {
      return false;
    }
  }
}
