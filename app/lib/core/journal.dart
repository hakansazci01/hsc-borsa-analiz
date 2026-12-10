// Strateji karar defteri (Meta ::DEV28) — gerekçe + kanıt, salt okunur.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class JournalEntry {
  final String reason;
  final String? net;
  final String freshness;
  final List<String> flags;

  JournalEntry(
      {required this.reason,
      required this.net,
      required this.freshness,
      required this.flags});

  factory JournalEntry.fromJson(Map<String, dynamic> j) {
    final f = j['risk_flags'];
    final r = j['regression'];
    return JournalEntry(
      reason: (j['reason'] ?? '').toString(),
      net: j['net']?.toString(),
      freshness: (j['freshness'] ?? 'BAYAT').toString(),
      flags: [
        if (f is List) ...f.map((e) => e.toString()),
        if (r is List) ...r.map((e) => e.toString()),
      ],
    );
  }
}

class JournalClient {
  final String host;
  JournalClient(this.host);

  Future<List<JournalEntry>> fetch() async {
    try {
      final req = await HttpClient()
          .getUrl(Uri.parse('${apiBase(host)}/journal?limit=5'));
      final resp = await req.close();
      if (resp.statusCode != 200) return [];
      final body = await utf8.decoder.bind(resp).join();
      final data = jsonDecode(body);
      if (data is! Map<String, dynamic> || data['ok'] != true) return [];
      final rows = data['entries'];
      if (rows is! List) return [];
      return rows
          .whereType<Map>()
          .map((m) => JournalEntry.fromJson(Map<String, dynamic>.from(m)))
          .toList();
    } catch (_) {
      return []; // fail-closed
    }
  }
}
