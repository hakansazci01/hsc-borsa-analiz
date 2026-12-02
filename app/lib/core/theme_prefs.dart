// Tema tercihi (Meta ::DEV56) — açık/koyu/otomatik, kalıcı, fail-closed.
import 'dart:io';

import 'package:flutter/material.dart';

const List<String> kThemeModes = ['açık', 'koyu', 'otomatik'];

class ThemePrefs {
  static final ValueNotifier<String> notifier =
      ValueNotifier<String>(load());

  static File get _file {
    final base = Platform.environment['HSC_DATA_DIR'] ?? Directory.current.path;
    return File('$base${Platform.pathSeparator}hsc_theme_mode');
  }

  static String load() {
    try {
      final value = _file.readAsStringSync().trim().toLowerCase();
      if (kThemeModes.contains(value)) return value;
    } catch (_) {
      // fail-closed: sistem temasına dön
    }
    return 'otomatik';
  }

  static ThemeMode mode(String value) {
    switch (value) {
      case 'açık':
        return ThemeMode.light;
      case 'koyu':
        return ThemeMode.dark;
      default:
        return ThemeMode.system; // fail-closed
    }
  }

  static void save(String value) {
    if (!kThemeModes.contains(value)) return; // fail-closed
    notifier.value = value;
    try {
      _file.writeAsStringSync(value);
    } catch (_) {
      // yazılamazsa oturumda kalır
    }
  }
}
