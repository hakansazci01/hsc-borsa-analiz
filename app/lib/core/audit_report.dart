// Denetim raporu (Meta ::DEV29) — salt okunur HTML önizleme.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class AuditReport {
  final String sha256;
  final int entries;

  AuditReport({required this.sha256, required this.entries});

  factory AuditReport.fromJson(Map<String, dynamic> j) => AuditReport(
        sha256: (j['sha256'] ?? '').toString(),
        entries: (j['count'] as num?)?.toInt() ?? 0,
      );
}

class AuditReportClient {
  final String host;
  AuditReportClient(this.host);

  Future<AuditReport?> fetch() async {
    try {
      final req = await HttpClient()
          .getUrl(Uri.parse('${apiBase(host)}/report?limit=10'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final data = jsonDecode(await utf8.decoder.bind(resp).join());
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      return AuditReport.fromJson(data);
    } catch (_) {
      return null; // fail-closed
    }
  }
}
