// Canlı aktivite rozeti (Meta ::DEV68) — tek bakışta bağlantı + senkron + emir yok.
import 'package:flutter/material.dart';

import 'accessibility_prefs.dart';
import 'l10n_runtime.dart';

String activityLabel(
    {required bool connected, required bool reconnecting, DateTime? lastSync}) {
  final state = reconnecting
      ? L.tr('YENİDEN_DENENİYOR')
      : (connected ? L.tr('BAĞLI') : L.tr('KOPTU'));
  final time = lastSync == null
      ? 'N/A'
      : '${lastSync.hour.toString().padLeft(2, '0')}:'
          '${lastSync.minute.toString().padLeft(2, '0')}';
  return '$state · ${L.tr('son senkron')} $time · ${L.tr('EMİR YOK')} · NO-GO';
}

/// AppBar'da ve ekran üstünde kullanılan kompakt durum rozeti.
Widget activityBadge(
    {required bool connected,
    required bool reconnecting,
    DateTime? lastSync,
    VoidCallback? onTap}) {
  final label = activityLabel(
      connected: connected, reconnecting: reconnecting, lastSync: lastSync);
  final color =
      reconnecting ? Colors.orange : (connected ? Colors.green : Colors.red);
  return accessible(
    label: '${L.tr('Canlı aktivite')}: $label. ${L.tr('Gerçek alım satım emri gönderilmez.')}',
    child: GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
        decoration: BoxDecoration(
          color: color.withValues(alpha: 0.12),
          borderRadius: BorderRadius.circular(12),
          border: Border.all(color: color, width: 1),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(connected ? Icons.cloud_done : Icons.cloud_off,
                size: 16, color: color),
            const SizedBox(width: 4),
            Text(label,
                style: TextStyle(
                    fontSize: 11, color: color, fontWeight: FontWeight.bold)),
          ],
        ),
      ),
    ),
  );
}
