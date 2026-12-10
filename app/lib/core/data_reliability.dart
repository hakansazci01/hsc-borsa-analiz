// Anlık veri güvenilirliği (Meta + Gemini ::DEV81/82) — salt okunur, NO-GO.
// Üstel geri çekilme + tazelik sınırı + sembol haritası temizlik kanıtı.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class DataReliability {
  final int timeframes;
  final double maxDelaySec;
  final int symbolsChecked;
  final int problems;

  DataReliability(
      {required this.timeframes,
      required this.maxDelaySec,
      required this.symbolsChecked,
      required this.problems});

  factory DataReliability.fromJson(
      Map<String, dynamic> policy, Map<String, dynamic> validation) {
    final tf = policy['timeframes'];
    return DataReliability(
      timeframes: tf is List ? tf.length : 0,
      maxDelaySec: (policy['max_delay_sec'] as num?)?.toDouble() ?? 0,
      symbolsChecked: (validation['checked'] as num?)?.toInt() ?? 0,
      problems: ((validation['invalid'] as List?)?.length ?? 0) +
          ((validation['duplicates'] as List?)?.length ?? 0),
    );
  }
}

class DataReliabilityClient {
  final String host;
  DataReliabilityClient(this.host);

  Future<DataReliability?> fetch() async {
    try {
      final p = await _get('${apiBase(host)}/data/freshness/policy');
      final v = await _get('${apiBase(host)}/global/validate');
      if (p == null || v == null || p['ok'] != true || v['ok'] != true) {
        return null;
      }
      if (p['verdict'] != 'NO-GO' || v['verdict'] != 'NO-GO') return null;
      return DataReliability.fromJson(p, v);
    } catch (_) {
      return null; // fail-closed
    }
  }

  Future<Map<String, dynamic>?> _get(String url) async {
    try {
      final req = await HttpClient().getUrl(Uri.parse(url));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final data = jsonDecode(await utf8.decoder.bind(resp).join());
      return data is Map<String, dynamic> ? data : null;
    } catch (_) {
      return null;
    }
  }
}
