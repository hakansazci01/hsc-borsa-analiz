// Tek sayfa sağlık paneli (Meta ::DEV11) — salt okunur, NO-GO.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

String _sv(dynamic v) => v == null ? '—' : v.toString();

class HealthSnapshot {
  final String verdict;
  final String latencyP95;
  final String headSeq;
  final String topReason;
  final int decisionCount;

  HealthSnapshot(
      {required this.verdict,
      required this.latencyP95,
      required this.headSeq,
      required this.topReason,
      required this.decisionCount});

  factory HealthSnapshot.fromJson(Map<String, dynamic> j) {
    final lat = j['latency'];
    final sync = j['sync'];
    final dec = j['decisions'];
    final tops = dec is Map ? dec['top_reasons'] : null;
    final first = tops is List && tops.isNotEmpty ? tops.first : null;
    return HealthSnapshot(
      verdict: _sv(j['verdict']),
      latencyP95: lat is Map ? '${_sv(lat['p95_ms'])} ms' : 'N/A',
      headSeq: sync is Map ? _sv(sync['head_seq']) : 'N/A',
      topReason: first is Map ? _sv(first['reason']) : '—',
      decisionCount: dec is Map ? (dec['count'] as num?)?.toInt() ?? 0 : 0,
    );
  }
}

class HealthClient {
  final String host;
  HealthClient(this.host);

  Future<HealthSnapshot?> fetch() async {
    try {
      final req =
          await HttpClient().getUrl(Uri.parse('${apiBase(host)}/health/panel'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final body = await utf8.decoder.bind(resp).join();
      final data = jsonDecode(body);
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      return HealthSnapshot.fromJson(data);
    } catch (_) {
      return null; // fail-closed: ağ yoksa null, donma yok
    }
  }
}
