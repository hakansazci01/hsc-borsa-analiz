// Sabit güvenlik banner'ı (Meta ::DEV60) — her ekranda PAPER-ONLY / NO-GO.
import 'package:flutter/material.dart';

import 'l10n_runtime.dart';

/// Ekran okuyucu için açıklayıcı etiket + yüksek kontrast görsel uyarı.
Widget safetyBanner({bool compact = false}) => Semantics(
      label: L.tr('Güvenlik: PAPER-ONLY. Gerçek alım satım emri GÖNDERİLMEZ. '
          'Tüm sonuçlar maliyet sonrası NET ve NO-GO kararıdır.'),
      container: true,
      child: Container(
        width: double.infinity,
        color: Colors.red.shade900,
        padding:
            EdgeInsets.symmetric(horizontal: 12, vertical: compact ? 4 : 8),
        child: Text(
          compact
              ? L.tr('PAPER-ONLY · GERÇEK EMİR YOK · NO-GO')
              : L.tr('PAPER-ONLY · GERÇEK ALIM-SATIM EMRİ GÖNDERİLMEZ · NO-GO'),
          textAlign: TextAlign.center,
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
          style: const TextStyle(
              color: Colors.white, fontWeight: FontWeight.bold, fontSize: 12),
        ),
      ),
    );
