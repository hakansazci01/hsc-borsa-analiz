// Günün özeti (Meta ::DEV42) — salt okunur, e-posta YOK, NO-GO.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class DailyDigest {
  final int decisions;
  final int nogoCount;
  final double? netTotal;
  final String? topReason;

  DailyDigest(
      {required this.decisions,
      required this.nogoCount,
      required this.netTotal,
      required this.topReason});

  factory DailyDigest.fromJson(Map<String, dynamic> j) => DailyDigest(
        decisions: (j['decisions'] as num?)?.toInt() ?? 0,
        nogoCount: (j['nogo_count'] as num?)?.toInt() ?? 0,
        netTotal:
            j['net_total'] is num ? (j['net_total'] as num).toDouble() : null,
        topReason: j['top_reason']?.toString(),
      );
}

class DigestClient {
  final String host;
  DigestClient(this.host);

  Future<DailyDigest?> fetch() async {
    try {
      final req =
          await HttpClient().getUrl(Uri.parse('${apiBase(host)}/digest'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final data = jsonDecode(await utf8.decoder.bind(resp).join());
      if (data is! Map<String, dynamic> || data['verdict'] != 'NO-GO') {
        return null;
      }
      return DailyDigest.fromJson(data);
    } catch (_) {
      return null; // fail-closed
    }
  }
}
