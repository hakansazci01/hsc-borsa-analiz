// Çalışma-zamanı çeviri katmanı testleri (4 dil + güvenlik metni).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/l10n_runtime.dart';

void main() {
  test('dil değişimi ve Türkçe geri dönüş', () {
    L.setLocale(const Locale('tr'));
    expect(L.tr('Hedef'), 'Hedef');
    L.setLocale(const Locale('en'));
    expect(L.tr('Hedef'), 'Target');
    L.setLocale(const Locale('de'));
    expect(L.tr('Hedef'), 'Ziel');
    L.setLocale(const Locale('ar'));
    expect(L.tr('Hedef'), 'الهدف');
    // Sözlükte olmayan metin aynen döner (davranış bozulmaz).
    expect(L.tr('bilinmeyen metin'), 'bilinmeyen metin');
    // Desteklenmeyen dil Türkçeye düşer.
    L.setLocale(const Locale('xx'));
    expect(L.dil, 'tr');
    expect(L.tr('Hedef'), 'Hedef');
  });

  test('güvenlik metni her dilde NO-GO içerir', () {
    const anahtar =
        'Bekleyen komutlar kuyrukta güvenle saklanır; veri kaybı yok, gerçek emir YOK, NO-GO korunur.';
    for (final dil in ['tr', 'en', 'de', 'ar']) {
      L.setLocale(Locale(dil));
      final metin = L.tr(anahtar);
      expect(metin.contains('NO-GO'), isTrue, reason: '$dil: $metin');
      // Anlamın tersine dönmediğini koru: olumsuzlama NO-GO'dan ÖNCE olmamalı.
      expect(metin.contains('لا يتم الحفاظ على NO-GO'), isFalse, reason: dil);
    }
  });

  test('kopma rehberi adımları çevrilir', () {
    L.setLocale(const Locale('en'));
    final adim = L.tr('Telefon ve bilgisayar aynı Wi-Fi ağında mı?');
    expect(adim, contains('Wi-Fi'));
    expect(adim, isNot(contains('Telefon')));
  });
}
