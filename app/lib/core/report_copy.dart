// Denetim raporunu panoya kopyala (Meta ::DEV39) — native share YOK.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class ReportCopyClient {
  final String host;
  ReportCopyClient(this.host);

  Future<String?> fetch({int limit = 50}) async {
    try {
      final req = await HttpClient()
          .getUrl(Uri.parse('${apiBase(host)}/report/text?limit=$limit'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final data = jsonDecode(await utf8.decoder.bind(resp).join());
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      final text = (data['text'] ?? '').toString();
      return text.isNotEmpty ? text : null;
    } catch (_) {
      return null; // fail-closed
    }
  }
}
