// Salt okunur dışa aktarma (Meta ::DEV18) — dosya yazmaz, emir yok.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class ExportClient {
  final String host;
  ExportClient(this.host);

  Future<String?> fetchCsv({int limit = 500}) async {
    try {
      final req = await HttpClient()
          .getUrl(Uri.parse('${apiBase(host)}/export?format=csv&limit=$limit'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      return await utf8.decoder.bind(resp).join();
    } catch (_) {
      return null; // fail-closed
    }
  }
}
