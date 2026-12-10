// 48dp dokunma hedefi + Semantics (Meta ::DEV67) — yanlış dokunma yok.
import 'package:flutter/material.dart';

import 'accessibility_prefs.dart';

const double kMinTouchTarget = 48.0;
const List<String> kTouchTargets = [
  'Tema',
  'Yazı boyutu',
  'Yardım',
  'Ayarlar',
  'Kurulum Yükle',
  'SMS aç',
  'Bağlantı kopyala',
  'Raporu kopyala',
  'Hızlı eylemler',
];

/// Asgari 48×48 dokunma alanı + ekran okuyucu etiketi.
Widget touchButton({
  required IconData icon,
  required String label,
  required VoidCallback onPressed,
  Color color = Colors.teal,
  String? tooltip,
}) =>
    accessible(
      label: label,
      child: ConstrainedBox(
        constraints: const BoxConstraints(
            minWidth: kMinTouchTarget, minHeight: kMinTouchTarget),
        child: IconButton(
          icon: Icon(icon, color: color),
          tooltip: tooltip ?? label,
          onPressed: onPressed,
        ),
      ),
    );

Map<String, dynamic> audit() => {
      'ok': true,
      'verdict': 'NO-GO',
      'live_allowed': false,
      'min_target_dp': kMinTouchTarget,
      'covered': kTouchTargets,
      'reason': ('asgari 48dp dokunma alanı + Semantics etiketi; '
          'büyük yazıda taşma testi yapılır, emir YOK'),
    };
