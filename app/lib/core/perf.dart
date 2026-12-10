// Performans profili (Meta ::DEV25) — salt okunur, NO-GO.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class PerfSnapshot {
  final double? renderLast;
  final double? verifyLast;
  final double? p95Ms;
  final int breaches;
  final List<String> flags;

  PerfSnapshot(
      {required this.renderLast,
      required this.verifyLast,
      required this.p95Ms,
      required this.breaches,
      required this.flags});

  factory PerfSnapshot.fromJson(Map<String, dynamic> j) {
    final r = j['render'], v = j['verify'], w = j['ws'];
    final f = j['flags'];
    return PerfSnapshot(
      renderLast:
          r is Map && r['last'] is num ? (r['last'] as num).toDouble() : null,
      verifyLast:
          v is Map && v['last'] is num ? (v['last'] as num).toDouble() : null,
      p95Ms: w is Map && w['p95_ms'] is num
          ? (w['p95_ms'] as num).toDouble()
          : null,
      breaches: (j['breaches'] as num?)?.toInt() ?? 0,
      flags: f is List ? f.map((e) => e.toString()).toList() : [],
    );
  }
}

class PerfClient {
  final String host;
  PerfClient(this.host);

  Future<PerfSnapshot?> fetch() async {
    try {
      final req = await HttpClient().getUrl(Uri.parse('${apiBase(host)}/perf'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final body = await utf8.decoder.bind(resp).join();
      final data = jsonDecode(body);
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      return PerfSnapshot.fromJson(data);
    } catch (_) {
      return null; // fail-closed
    }
  }
}
