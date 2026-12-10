// Parametre önerileri (Meta ::DEV14) — salt okunur, ASLA uygulanmaz.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class Suggestion {
  final String code;
  final String title;
  final bool applied;

  Suggestion({required this.code, required this.title, required this.applied});

  factory Suggestion.fromJson(Map<String, dynamic> j) => Suggestion(
        code: (j['code'] ?? '').toString(),
        title: (j['title'] ?? '').toString(),
        applied: j['applied'] == true,
      );
}

class SuggestionClient {
  final String host;
  SuggestionClient(this.host);

  Future<List<Suggestion>> fetch() async {
    try {
      final req = await HttpClient()
          .getUrl(Uri.parse('${apiBase(host)}/suggestions?limit=100'));
      final resp = await req.close();
      if (resp.statusCode != 200) return [];
      final body = await utf8.decoder.bind(resp).join();
      final data = jsonDecode(body);
      if (data is! Map<String, dynamic> || data['ok'] != true) return [];
      final rows = data['suggestions'];
      if (rows is! List) return [];
      return rows
          .whereType<Map>()
          .map((m) => Suggestion.fromJson(Map<String, dynamic>.from(m)))
          .toList();
    } catch (_) {
      return []; // fail-closed
    }
  }
}
