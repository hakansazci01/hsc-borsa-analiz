// F1 çeviri kapsamı: İngilizce ARB, Türkçedeki tüm anahtarları içermeli.
import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

Map<String, dynamic> _arb(String yol) {
  final veri = jsonDecode(File(yol).readAsStringSync()) as Map<String, dynamic>;
  return veri;
}

void main() {
  test('app_en.arb tüm app_tr.arb anahtarlarını kapsar', () {
    final tr = _arb('lib/l10n/app_tr.arb');
    final en = _arb('lib/l10n/app_en.arb');
    final trAnahtarlar = tr.keys
        .where((k) => !k.startsWith('@'))
        .toSet();
    final enAnahtarlar = en.keys
        .where((k) => !k.startsWith('@'))
        .toSet();
    final eksik = trAnahtarlar.difference(enAnahtarlar);
    expect(eksik, isEmpty, reason: 'Eksik İngilizce çeviriler: $eksik');
  });

  test('yer tutucular iki dilde aynı', () {
    final tr = _arb('lib/l10n/app_tr.arb');
    final en = _arb('lib/l10n/app_en.arb');
    final desen = RegExp(r'\{(\w+)\}');
    for (final k in tr.keys.where((k) => !k.startsWith('@'))) {
      final trYer = desen.allMatches('${tr[k]}').map((m) => m.group(1)).toSet();
      final enYer = desen.allMatches('${en[k]}').map((m) => m.group(1)).toSet();
      expect(enYer, trYer, reason: '$k: yer tutucular uyuşmuyor');
    }
  });
}
