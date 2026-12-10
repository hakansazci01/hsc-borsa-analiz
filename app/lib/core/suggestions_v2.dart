// Öneri motoru v2 (Meta ::DEV31) — kanıt birleşimi, uygulama YOK.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class SuggestionV2 {
  final List<String> titles;
  final int count;

  SuggestionV2({required this.titles, required this.count});

  factory SuggestionV2.fromJson(Map<String, dynamic> j) {
    final rows = j['actions'];
    return SuggestionV2(
      titles: rows is List
          ? rows
              .whereType<Map>()
              .map((m) => (m['title'] ?? '').toString())
              .toList()
          : [],
      count: (j['count'] as num?)?.toInt() ?? 0,
    );
  }
}

class SuggestionV2Client {
  final String host;
  SuggestionV2Client(this.host);

  Future<SuggestionV2?> fetch() async {
    try {
      final req = await HttpClient()
          .getUrl(Uri.parse('${apiBase(host)}/suggestions/v2'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final data = jsonDecode(await utf8.decoder.bind(resp).join());
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      return SuggestionV2.fromJson(data);
    } catch (_) {
      return null; // fail-closed
    }
  }
}
