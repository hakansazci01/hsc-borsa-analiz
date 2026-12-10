// Tek sayfa sistem özeti (Meta ::DEV41) — salt okunur, NO-GO.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class SystemOverview {
  final String freshness;
  final double? drawdown;
  final double? lastNet;
  final String lastReason;
  final List<String> regressions;

  SystemOverview(
      {required this.freshness,
      required this.drawdown,
      required this.lastNet,
      required this.lastReason,
      required this.regressions});

  factory SystemOverview.fromJson(Map<String, dynamic> j) {
    final r = j['risk'], d = j['last_decision'], rg = j['regressions'];
    return SystemOverview(
      freshness: (j['freshness'] ?? 'BAYAT').toString(),
      drawdown: r is Map && r['max_drawdown'] is num
          ? (r['max_drawdown'] as num).toDouble()
          : null,
      lastNet:
          d is Map && d['net'] is num ? (d['net'] as num).toDouble() : null,
      lastReason: d is Map ? (d['reason'] ?? '').toString() : '',
      regressions: rg is List ? rg.map((e) => e.toString()).toList() : [],
    );
  }
}

class OverviewClient {
  final String host;
  OverviewClient(this.host);

  Future<SystemOverview?> fetch() async {
    try {
      final req =
          await HttpClient().getUrl(Uri.parse('${apiBase(host)}/overview'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final data = jsonDecode(await utf8.decoder.bind(resp).join());
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      return SystemOverview.fromJson(data);
    } catch (_) {
      return null; // fail-closed
    }
  }
}
