// Run geçmişi grafiği verisi (Meta ::DEV13) — salt okunur, NO-GO.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class HistoryPoint {
  final String at;
  final String reason;
  final double net;

  HistoryPoint({required this.at, required this.reason, required this.net});

  factory HistoryPoint.fromJson(Map<String, dynamic> j) => HistoryPoint(
        at: (j['at'] ?? '').toString(),
        reason: (j['reason'] ?? '').toString(),
        net: (j['net'] is num) ? (j['net'] as num).toDouble() : 0.0,
      );
}

class HistoryClient {
  final String host;
  HistoryClient(this.host);

  Future<List<HistoryPoint>> fetch({int limit = 30}) async {
    try {
      final req = await HttpClient()
          .getUrl(Uri.parse('${apiBase(host)}/history?limit=$limit'));
      final resp = await req.close();
      if (resp.statusCode != 200) return [];
      final body = await utf8.decoder.bind(resp).join();
      final data = jsonDecode(body);
      if (data is! Map<String, dynamic> || data['ok'] != true) return [];
      final pts = data['points'];
      if (pts is! List) return [];
      return pts
          .whereType<Map>()
          .map((m) => HistoryPoint.fromJson(Map<String, dynamic>.from(m)))
          .toList();
    } catch (_) {
      return []; // fail-closed
    }
  }
}
