// Çoklu zaman aralığı analizi (Meta ::DEV30) — salt okuma, NO-GO.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class TimeframeRow {
  final String interval;
  final double? net;
  final bool ok;

  TimeframeRow({required this.interval, required this.net, required this.ok});

  factory TimeframeRow.fromJson(Map<String, dynamic> j) => TimeframeRow(
        interval: (j['interval'] ?? '').toString(),
        net: j['net'] is num ? (j['net'] as num).toDouble() : null,
        ok: j['ok'] == true,
      );
}

class TimeframeSnapshot {
  final List<TimeframeRow> rows;
  final String? best;

  TimeframeSnapshot({required this.rows, required this.best});

  factory TimeframeSnapshot.fromJson(Map<String, dynamic> j) {
    final rows = j['rows'];
    return TimeframeSnapshot(
      rows: rows is List
          ? rows
              .whereType<Map>()
              .map((m) => TimeframeRow.fromJson(Map<String, dynamic>.from(m)))
              .toList()
          : [],
      best: j['best_interval']?.toString(),
    );
  }
}

class TimeframeClient {
  final String host;
  TimeframeClient(this.host);

  Future<TimeframeSnapshot?> fetch() async {
    try {
      final req = await HttpClient()
          .getUrl(Uri.parse('${apiBase(host)}/timeframes?symbol=BTC_TRY'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final data = jsonDecode(await utf8.decoder.bind(resp).join());
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      return TimeframeSnapshot.fromJson(data);
    } catch (_) {
      return null; // fail-closed
    }
  }
}
