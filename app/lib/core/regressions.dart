// Regresyon alarmı (Meta ::DEV24) — öneri, otomatik uygulama YOK.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class RegressionAlert {
  final String code;
  final String message;
  final String rollbackSuggestion;
  final bool applied;

  RegressionAlert(
      {required this.code,
      required this.message,
      required this.rollbackSuggestion,
      required this.applied});

  factory RegressionAlert.fromJson(Map<String, dynamic> j) => RegressionAlert(
        code: (j['code'] ?? '').toString(),
        message: (j['message'] ?? '').toString(),
        rollbackSuggestion: (j['rollback_suggestion'] ?? 'yok').toString(),
        applied: j['applied'] == true,
      );
}

class RegressionClient {
  final String host;
  RegressionClient(this.host);

  Future<List<RegressionAlert>> fetch() async {
    try {
      final req = await HttpClient()
          .getUrl(Uri.parse('${apiBase(host)}/regressions?limit=200'));
      final resp = await req.close();
      if (resp.statusCode != 200) return [];
      final body = await utf8.decoder.bind(resp).join();
      final data = jsonDecode(body);
      if (data is! Map<String, dynamic> || data['ok'] != true) return [];
      final rows = data['alerts'];
      if (rows is! List) return [];
      return rows
          .whereType<Map>()
          .map((m) => RegressionAlert.fromJson(Map<String, dynamic>.from(m)))
          .toList();
    } catch (_) {
      return []; // fail-closed
    }
  }
}
