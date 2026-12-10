// Çoklu sembol paper portföy (Meta ::DEV17) — salt okunur, NO-GO.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class PortfolioSymbol {
  final String symbol;
  final double net;
  final double? hodlNet;

  PortfolioSymbol(
      {required this.symbol, required this.net, required this.hodlNet});

  factory PortfolioSymbol.fromJson(Map<String, dynamic> j) => PortfolioSymbol(
        symbol: (j['symbol'] ?? '').toString(),
        net: (j['net'] is num) ? (j['net'] as num).toDouble() : 0.0,
        hodlNet:
            j['hodl_net'] is num ? (j['hodl_net'] as num).toDouble() : null,
      );
}

class PortfolioSnapshot {
  final int symbols;
  final double netTotal;
  final List<PortfolioSymbol> bySymbol;

  PortfolioSnapshot(
      {required this.symbols, required this.netTotal, required this.bySymbol});

  factory PortfolioSnapshot.fromJson(Map<String, dynamic> j) {
    final rows = j['by_symbol'];
    return PortfolioSnapshot(
      symbols: (j['symbols'] as num?)?.toInt() ?? 0,
      netTotal:
          (j['net_total'] is num) ? (j['net_total'] as num).toDouble() : 0.0,
      bySymbol: rows is List
          ? rows
              .whereType<Map>()
              .map(
                  (m) => PortfolioSymbol.fromJson(Map<String, dynamic>.from(m)))
              .toList()
          : [],
    );
  }
}

class PortfolioClient {
  final String host;
  PortfolioClient(this.host);

  /// Gerçek BTC/ETH verisiyle portföyü yeniler (salt OKUMA, emir YOK).
  Future<bool> refresh() async {
    try {
      final req = await HttpClient()
          .postUrl(Uri.parse('${apiBase(host)}/portfolio/refresh'));
      final resp = await req.close();
      return resp.statusCode == 200;
    } catch (_) {
      return false; // fail-closed
    }
  }

  Future<PortfolioSnapshot?> fetch() async {
    try {
      final req =
          await HttpClient().getUrl(Uri.parse('${apiBase(host)}/portfolio'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final body = await utf8.decoder.bind(resp).join();
      final data = jsonDecode(body);
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      return PortfolioSnapshot.fromJson(data);
    } catch (_) {
      return null; // fail-closed
    }
  }
}
