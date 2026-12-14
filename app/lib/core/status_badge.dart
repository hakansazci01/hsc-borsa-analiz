// NO-GO + son NET özet rozeti (Meta ::DEV36) — fail-closed, salt okunur.
import 'l10n_runtime.dart';

class SummaryBadge {
  final String verdict;
  final String netText;
  final String detail;
  final bool stale;

  SummaryBadge(
      {required this.verdict,
      required this.netText,
      required this.detail,
      required this.stale});

  /// Bağlantı yoksa veya veri bayatsa NET gösterilmez: NO-GO / N/A.
  static SummaryBadge build(
      {required bool connected,
      required bool stale,
      double? net,
      DateTime? confirmedAt}) {
    final show = connected && !stale && net != null;
    final time = confirmedAt == null
        ? 'N/A'
        : '${confirmedAt.hour}:${confirmedAt.minute.toString().padLeft(2, '0')}';
    return SummaryBadge(
      verdict: 'NO-GO',
      netText: show ? '₺${net.toStringAsFixed(2)}' : 'N/A',
      detail: '${L.tr('son doğrulanan')}: $time'
          '${stale ? ' · ${L.tr('VERİ BAYAT')}' : ''}',
      stale: stale || !connected,
    );
  }
}
