// Mobil hızlı eylemler (Meta ::DEV38) — yalnızca backend'in izinli komutları.
// AL/SAT/emir YOK, para hareketi YOK, NO-GO korunur.
import 'l10n_runtime.dart';

class QuickAction {
  final String action;
  final String title;
  final String detail;

  const QuickAction(this.action, this.title, this.detail);
}

List<QuickAction> get kQuickActions => [
      QuickAction('status_request', L.tr('Durum sorgula'),
          L.tr('Backend sağlık ve son seq durumunu sorar; yan etki YOK.')),
      QuickAction('focus_page', L.tr('Sayfa odağı'),
          L.tr('Hedef cihazda ilgili paneli öne getirir; emir değildir.')),
      QuickAction('pause_monitor', L.tr('İzlemeyi duraklat'),
          L.tr('Sinyal izlemeyi geçici duraklatır; canlı emir açmaz.')),
    ];

/// Bilinmeyen/emir içeren eylemler reddedilir (fail-closed).
bool isAllowed(String action) => kQuickActions.any((a) => a.action == action);
