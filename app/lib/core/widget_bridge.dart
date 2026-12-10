// Ana ekran widget'ına GERÇEK veriyi iletir (salt görüntü; emir göndermez).
// Native taraf: MainActivity "…/widget" kanalı → HSCWidgetProvider.
import 'package:flutter/services.dart';

class WidgetBridge {
  static const MethodChannel _ch =
      MethodChannel('com.example.hsc_borsa_analiz/widget');

  /// [netTotal] ör. "₺1.234,56" · [connectionStatus] CONNECTED/DISCONNECTED.
  static Future<bool> update(
      {required String netTotal, required String connectionStatus}) async {
    try {
      final r = await _ch.invokeMethod<bool>('update', {
        'net_total': netTotal,
        'connection_status': connectionStatus,
      });
      return r ?? false;
    } catch (_) {
      return false; // widget opsiyonel: hata uygulamayı etkilemez
    }
  }
}
