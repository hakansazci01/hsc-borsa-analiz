// Veri tazeliği alarmı (Meta ::DEV27) — bayat kanıt geçersiz, NO-GO.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class FreshnessSnapshot {
  final bool stale;
  final double? ageSec;
  final String evidence;

  FreshnessSnapshot(
      {required this.stale, required this.ageSec, required this.evidence});

  factory FreshnessSnapshot.fromJson(Map<String, dynamic> j) =>
      FreshnessSnapshot(
        stale: j['stale'] == true,
        ageSec: j['age_sec'] is num ? (j['age_sec'] as num).toDouble() : null,
        evidence: (j['evidence'] ?? 'BAYAT').toString(),
      );
}

class FreshnessClient {
  final String host;
  FreshnessClient(this.host);

  Future<FreshnessSnapshot?> fetch() async {
    try {
      final req =
          await HttpClient().getUrl(Uri.parse('${apiBase(host)}/freshness'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final body = await utf8.decoder.bind(resp).join();
      final data = jsonDecode(body);
      if (data is! Map<String, dynamic>) return null;
      return FreshnessSnapshot.fromJson(data);
    } catch (_) {
      return null; // fail-closed
    }
  }
}
