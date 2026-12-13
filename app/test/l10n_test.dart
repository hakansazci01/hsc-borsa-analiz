// F1 çeviri kapsamı: İngilizce ARB, Türkçedeki tüm anahtarları içermeli.
import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

Map<String, dynamic> _arb(String yol) {
  final veri = jsonDecode(File(yol).readAsStringSync()) as Map<String, dynamic>;
  return veri;
}

void main() {
  for (final dil in ['en', 'de', 'ar']) {
    test('app_$dil.arb tüm app_tr.arb anahtarlarını kapsar', () {
      final tr = _arb('lib/l10n/app_tr.arb');
      final hedef = _arb('lib/l10n/app_$dil.arb');
      final trAnahtarlar = tr.keys
          .where((k) => !k.startsWith('@'))
          .toSet();
      final hedefAnahtarlar = hedef.keys
          .where((k) => !k.startsWith('@'))
          .toSet();
      final eksik = trAnahtarlar.difference(hedefAnahtarlar);
      expect(eksik, isEmpty, reason: 'Eksik $dil çevirileri: $eksik');
    });
  }

  test('yer tutucular tüm dillerde aynı', () {
    final tr = _arb('lib/l10n/app_tr.arb');
    final desen = RegExp(r'\{(\w+)\}');
    for (final dil in ['en', 'de', 'ar']) {
      final hedef = _arb('lib/l10n/app_$dil.arb');
      for (final k in tr.keys.where((k) => !k.startsWith('@'))) {
        final trYer = desen.allMatches('${tr[k]}').map((m) => m.group(1)).toSet();
        final hedefYer = desen.allMatches('${hedef[k] ?? ''}').map((m) => m.group(1)).toSet();
        expect(hedefYer, trYer, reason: '$dil · $k: yer tutucular uyuşmuyor');
      }
    }
  });
}
