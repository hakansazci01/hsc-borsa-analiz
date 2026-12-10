// Haftalık özet (Meta ::DEV22) — salt okunur, push YOK, NO-GO.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class WeeklySnapshot {
  final int decisions;
  final double? netTotal;
  final String topReason;
  final List<String> riskFlags;

  WeeklySnapshot(
      {required this.decisions,
      required this.netTotal,
      required this.topReason,
      required this.riskFlags});

  factory WeeklySnapshot.fromJson(Map<String, dynamic> j) {
    final rows = j['top_reasons'];
    final first = rows is List && rows.isNotEmpty ? rows.first : null;
    final flags = j['risk_flags'];
    return WeeklySnapshot(
      decisions: (j['decisions'] as num?)?.toInt() ?? 0,
      netTotal:
          j['net_total'] is num ? (j['net_total'] as num).toDouble() : null,
      topReason: first is Map ? (first['reason'] ?? '').toString() : '—',
      riskFlags: flags is List ? flags.map((e) => e.toString()).toList() : [],
    );
  }
}

class WeeklyClient {
  final String host;
  WeeklyClient(this.host);

  Future<WeeklySnapshot?> fetch() async {
    try {
      final req =
          await HttpClient().getUrl(Uri.parse('${apiBase(host)}/weekly'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final body = await utf8.decoder.bind(resp).join();
      final data = jsonDecode(body);
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      return WeeklySnapshot.fromJson(data);
    } catch (_) {
      return null; // fail-closed
    }
  }
}
