// Dünya borsaları (Meta ::DEV74) — salt okunur, anahtar YOK, emir YOK.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class GlobalMarkets {
  final int exchangeCount;
  final int symbolCount;
  final int regionCount;

  GlobalMarkets(
      {required this.exchangeCount,
      required this.symbolCount,
      required this.regionCount});

  factory GlobalMarkets.fromJson(Map<String, dynamic> j) {
    final rows = j['regions'];
    return GlobalMarkets(
      exchangeCount: (j['exchange_count'] as num?)?.toInt() ?? 0,
      symbolCount: (j['symbol_count'] as num?)?.toInt() ?? 0,
      regionCount: rows is List ? rows.length : 0,
    );
  }
}

class GlobalMarketsClient {
  final String host;
  GlobalMarketsClient(this.host);

  Future<GlobalMarkets?> fetch() async {
    try {
      final req = await HttpClient()
          .getUrl(Uri.parse('${apiBase(host)}/global/markets'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final data = jsonDecode(await utf8.decoder.bind(resp).join());
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      if (data['verdict'] != 'NO-GO' || data['go'] == true) return null;
      return GlobalMarkets.fromJson(data);
    } catch (_) {
      return null; // fail-closed
    }
  }
}
