// Dil tercihi (tr/en) - dosya tabanlı, native eklenti YOK.
// Tercih yoksa null döner ve uygulama cihaz dilini kullanır.
import 'dart:io';

import 'package:flutter/material.dart';

import 'data_dir.dart';

class LanguagePrefs {
  static const List<String> desteklenen = ['tr', 'en', 'de', 'ar'];

  static final ValueNotifier<Locale?> notifier = ValueNotifier<Locale?>(load());

  static File get _file => appDataFile('hsc_dil');

  static Locale? load() {
    try {
      final k = _file.readAsStringSync().trim().toLowerCase();
      if (desteklenen.contains(k)) return Locale(k);
    } catch (_) {
      // dosya yok/bozuk: cihaz dili kullanılır
    }
    return null;
  }

  static String get kod => notifier.value?.languageCode ?? 'tr';

  static Future<void> save(String kod) async {
    final k = desteklenen.contains(kod) ? kod : 'tr';
    try {
      await _file.writeAsString(k);
    } catch (_) {
      // yazılamazsa oturum boyunca geçerli olur
    }
    notifier.value = Locale(k);
  }
}
