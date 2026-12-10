// Portföy risk metrikleri (Meta ::DEV21) — salt okunur, NO-GO.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class RiskSnapshot {
  final double drawdown;
  final double? volatility;
  final String topSymbol;
  final double share;
  final int samples;

  RiskSnapshot(
      {required this.drawdown,
      required this.volatility,
      required this.topSymbol,
      required this.share,
      required this.samples});

  factory RiskSnapshot.fromJson(Map<String, dynamic> j) {
    final c = j['concentration'];
    return RiskSnapshot(
      drawdown: (j['max_drawdown'] is num)
          ? (j['max_drawdown'] as num).toDouble()
          : 0.0,
      volatility:
          j['volatility'] is num ? (j['volatility'] as num).toDouble() : null,
      topSymbol: c is Map ? (c['symbol'] ?? '—').toString() : '—',
      share:
          c is Map && c['share'] is num ? (c['share'] as num).toDouble() : 0.0,
      samples: (j['samples'] as num?)?.toInt() ?? 0,
    );
  }
}

class RiskClient {
  final String host;
  RiskClient(this.host);

  Future<RiskSnapshot?> fetch() async {
    try {
      final req = await HttpClient().getUrl(Uri.parse('${apiBase(host)}/risk'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final body = await utf8.decoder.bind(resp).join();
      final data = jsonDecode(body);
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      return RiskSnapshot.fromJson(data);
    } catch (_) {
      return null; // fail-closed
    }
  }
}
