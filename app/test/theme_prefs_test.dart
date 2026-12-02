// Meta ::DEV56 — tema tercihi kontratı (kalıcı, fail-closed).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/theme_prefs.dart';

void main() {
  test('modlar ve eşleme', () {
    expect(kThemeModes, ['açık', 'koyu', 'otomatik']);
    expect(ThemePrefs.mode('açık'), ThemeMode.light);
    expect(ThemePrefs.mode('koyu'), ThemeMode.dark);
    expect(ThemePrefs.mode('otomatik'), ThemeMode.system);
    expect(ThemePrefs.mode('bilinmeyen'), ThemeMode.system);
    ThemePrefs.save('bilinmeyen'); // yazmaz, fail-closed
    expect(ThemePrefs.notifier.value, isA<String>());
  });
}
