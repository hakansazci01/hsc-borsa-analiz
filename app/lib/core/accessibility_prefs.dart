// Mobil erişilebilirlik (Meta ::DEV55) — yazı boyutu + Semantics yardımcıları.
import 'dart:io';

import 'package:flutter/widgets.dart';

const List<String> kTextSizes = ['küçük', 'normal', 'büyük'];

/// Erişilebilirlik etiketi — ekran okuyucu için açıklayıcı, salt görsel değil.
Widget accessible({required String label, required Widget child}) =>
    Semantics(label: label, container: true, child: child);

class AccessibilityPrefs {
  /// Canlı güncellenen yazı ölçeği — tema değişimi yeniden açmadan uygulanır.
  static final ValueNotifier<double> notifier =
      ValueNotifier<double>(scale(load()));

  static const double kSmall = 0.90;
  static const double kNormal = 1.0;
  static const double kLarge = 1.15;

  static File get _file {
    final base = Platform.environment['HSC_DATA_DIR'] ?? Directory.current.path;
    return File('$base${Platform.pathSeparator}hsc_text_size');
  }

  static String load() {
    try {
      final value = _file.readAsStringSync().trim().toLowerCase();
      if (kTextSizes.contains(value)) return value;
    } catch (_) {
      // fail-closed: belirsizse normal
    }
    return 'normal';
  }

  static double scale(String mode) {
    switch (mode) {
      case 'küçük':
        return kSmall;
      case 'büyük':
        return kLarge;
      default:
        return kNormal; // fail-closed
    }
  }

  static void save(String mode) {
    if (!kTextSizes.contains(mode)) return; // fail-closed
    notifier.value = scale(mode);
    try {
      _file.writeAsStringSync(mode);
    } catch (_) {
      // yazılamazsa geçerli oturumda kalır
    }
  }
}
