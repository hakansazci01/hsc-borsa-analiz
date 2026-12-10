// HSC Borsa Analiz - Share Service
// Handles sharing decisions, portfolio, alerts via system share sheet
import 'package:share_plus/share_plus.dart';
import 'package:flutter/services.dart';

import 'ws_client.dart';

class ShareService {
  static final ShareService _instance = ShareService._internal();
  factory ShareService() => _instance;
  ShareService._internal();

  Future<void> initialize({required WsClient wsClient}) async {}

  /// Share a decision with analysis
  Future<void> shareDecision({
    required String symbol,
    required String action,
    required double net,
    required String reasonCode,
    required String fingerprint,
    required double price,
    String? hodlComparison,
  }) async {
    final text = _formatDecisionText(
      symbol: symbol,
      action: action,
      net: net,
      reasonCode: reasonCode,
      fingerprint: fingerprint,
      price: price,
      hodlComparison: hodlComparison,
    );

    await Share.share(text, subject: 'HSC Karar: $symbol $action');
  }

  /// Share portfolio summary
  Future<void> sharePortfolio({
    required double totalNet,
    required double totalHodlNet,
    required int positionCount,
    required List<Map<String, dynamic>> positions,
  }) async {
    final text = _formatPortfolioText(
      totalNet: totalNet,
      totalHodlNet: totalHodlNet,
      positionCount: positionCount,
      positions: positions,
    );

    await Share.share(text, subject: 'HSC Portföy Özeti');
  }

  /// Share price alert
  Future<void> shareAlert({
    required String symbol,
    required double price,
    required String condition,
    required double changePct,
  }) async {
    final text = '''
📈 HSC Fiyat Alarmı

Sembol: $symbol
Fiyat: ₺${price.toStringAsFixed(2)}
Koşul: $condition
Değişim: %${changePct.toStringAsFixed(2)}

HSC Borsa Analiz ile takip ediliyor.
''';

    await Share.share(text, subject: 'HSC Alarm: $symbol');
  }

  /// Share risk alert
  Future<void> shareRiskAlert({
    required String riskType,
    required double value,
    required double limit,
    required String message,
  }) async {
    final text = '''
⚠️ HSC Risk Uyarısı

Tip: $riskType
Mevcut Değer: ${value.toStringAsFixed(2)}
Limit: ${limit.toStringAsFixed(2)}
Mesaj: $message

HSC Borsa Analiz - NO-GO korumalı
''';

    await Share.share(text, subject: 'HSC Risk Uyarısı');
  }

  /// Share experiment evidence
  Future<void> shareEvidence({
    required String criterion,
    required double dsr,
    required double pbo,
    required double oosExpectancy,
    required int trades,
    required double maxDrawdown,
    required String verdict,
  }) async {
    final text = '''
📊 HSC Deney Kanıtı

Kriter: $criterion
DSR: ${dsr.toStringAsFixed(2)}
PBO: ${pbo.toStringAsFixed(2)}
OOS Expectancy: ${oosExpectancy.toStringAsFixed(4)}
İşlem Sayısı: $trades
Max Drawdown: %${maxDrawdown.toStringAsFixed(2)}
Sonuç: $verdict

HSC Borsa Analiz - Paper Only, NO-GO
''';

    await Share.share(text, subject: 'HSC Kanıt: $criterion');
  }

  /// Share deep link for install
  Future<void> shareInstallLink(String deepLink) async {
    final text = '''
📱 HSC Borsa Analiz Mobil Uygulaması

Bu bağlantı ile uygulamayı kurabilirsiniz:
$deepLink

Windows backend ile eşleşerek paper trading terminali sağlar.
Gerçek emir GÖNDERMEZ - NO-GO korumalı.
''';

    await Share.share(text, subject: 'HSC Kurulum Bağlantısı');
  }

  /// Share audit report
  Future<void> shareAuditReport(String reportText) async {
    await Share.shareXFiles([
      XFile.fromData(
        Uint8List.fromList(reportText.codeUnits),
        name: 'hsc_audit_report_${DateTime.now().toIso8601String()}.txt',
        mimeType: 'text/plain',
      ),
    ], subject: 'HSC Denetim Raporu');
  }

  String _formatDecisionText({
    required String symbol,
    required String action,
    required double net,
    required String reasonCode,
    required String fingerprint,
    required double price,
    String? hodlComparison,
  }) {
    final hodlText =
        hodlComparison != null ? '\nHODL Karşılaştırma: $hodlComparison' : '';
    return '''
🎯 HSC Karar Bildirimi

Sembol: $symbol
Eylem: $action
Fiyat: ₺${price.toStringAsFixed(2)}
NET Sonuç: ₺${net.toStringAsFixed(2)}
Gerekçe: $reasonCode
Fingerprint: $fingerprint$hodlText

HSC Borsa Analiz - Paper Only, NO-GO
Tüm kararlar maliyet sonrası NET hesaplanır.
''';
  }

  String _formatPortfolioText({
    required double totalNet,
    required double totalHodlNet,
    required int positionCount,
    required List<Map<String, dynamic>> positions,
  }) {
    final buffer = StringBuffer();
    buffer.writeln('📊 HSC Portföy Özeti');
    buffer.writeln('');
    buffer.writeln('Toplam NET: ₺${totalNet.toStringAsFixed(2)}');
    buffer.writeln('HODL NET: ₺${totalHodlNet.toStringAsFixed(2)}');
    buffer.writeln('Pozisyon Sayısı: $positionCount');
    buffer.writeln('');
    buffer.writeln('Pozisyonlar:');

    for (final pos in positions) {
      buffer.writeln(
        '  ${pos['symbol']}: ${pos['quantity']} adet @ ₺${pos['avgEntry']} → ₺${pos['currentPrice']} (NET: ₺${pos['net']})',
      );
    }

    buffer.writeln('');
    buffer.writeln('HSC Borsa Analiz - Paper Only, NO-GO');

    return buffer.toString();
  }
}
