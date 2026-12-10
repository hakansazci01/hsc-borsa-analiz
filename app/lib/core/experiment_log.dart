// Kağıt üstü deney kayıt defteri (Meta ::DEV45) — kanıt kaydı, çalıştırma YOK.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class ExperimentLogSnapshot {
  final int count;
  final int shown;
  final bool autoRun;

  ExperimentLogSnapshot(
      {required this.count, required this.shown, required this.autoRun});

  factory ExperimentLogSnapshot.fromJson(Map<String, dynamic> j) =>
      ExperimentLogSnapshot(
        count: (j['count'] as num?)?.toInt() ?? 0,
        shown: (j['runs'] is List) ? (j['runs'] as List).length : 0,
        autoRun: j['auto_run'] == true,
      );
}

class ExperimentLogClient {
  final String host;
  ExperimentLogClient(this.host);

  Future<ExperimentLogSnapshot?> fetch() async {
    try {
      final req = await HttpClient()
          .getUrl(Uri.parse('${apiBase(host)}/experiment-log?limit=5'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final data = jsonDecode(await utf8.decoder.bind(resp).join());
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      if (data['verdict'] != 'NO-GO' || data['auto_run'] == true) return null;
      return ExperimentLogSnapshot.fromJson(data);
    } catch (_) {
      return null; // fail-closed
    }
  }

  /// Kanıtı kaydeder; hiçbir deneme çalıştırılmaz.
  Future<Map<String, dynamic>?> submit(Map<String, dynamic> evidence) async {
    try {
      final req = await HttpClient()
          .postUrl(Uri.parse('${apiBase(host)}/experiment-log'));
      req.headers.contentType = ContentType.json;
      req.write(jsonEncode({'evidence': evidence, 'actor': 'mobil'}));
      final resp = await req.close();
      final data = jsonDecode(await utf8.decoder.bind(resp).join());
      if (data is! Map<String, dynamic>) return null;
      return {
        'ok': data['ok'] == true,
        'reason': (data['reason'] ?? '').toString(),
        'id': (data['id'] ?? '').toString()
      };
    } catch (_) {
      return null; // fail-closed
    }
  }
}
