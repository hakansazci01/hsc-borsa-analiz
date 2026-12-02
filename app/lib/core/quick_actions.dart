// Mobil hızlı eylemler (Meta ::DEV38) — yalnızca backend'in izinli komutları.
// AL/SAT/emir YOK, para hareketi YOK, NO-GO korunur.
class QuickAction {
  final String action;
  final String title;
  final String detail;

  const QuickAction(this.action, this.title, this.detail);
}

const List<QuickAction> kQuickActions = [
  QuickAction('status_request', 'Durum sorgula',
      'Backend sağlık ve son seq durumunu sorar; yan etki YOK.'),
  QuickAction('focus_page', 'Sayfa odağı',
      'Hedef cihazda ilgili paneli öne getirir; emir değildir.'),
  QuickAction('pause_monitor', 'İzlemeyi duraklat',
      'Sinyal izlemeyi geçici duraklatır; canlı emir açmaz.'),
];

/// Bilinmeyen/emir içeren eylemler reddedilir (fail-closed).
bool isAllowed(String action) =>
    kQuickActions.any((a) => a.action == action);
