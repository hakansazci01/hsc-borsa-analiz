// Meta ::DEV37 — yardım içeriği kontratı (salt metin, emir YOK).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/help_content.dart';

void main() {
  test('yardım başlıkları ve güvenlik anahtar kelimeleri', () {
    expect(kHelpSections.length, greaterThanOrEqualTo(6));
    final all = kHelpSections.map((s) => '${s.title} ${s.body}').join(' ');
    for (final key in ['NO-GO', 'IP', 'BAYAT', 'emir', 'paper_only']) {
      expect(all.toLowerCase(), contains(key.toLowerCase()));
    }
    expect(kHelpSections.first.title, isNotEmpty);
  });

  test('DEV66 kısayolları mevcut', () {
    final actions = kHelpSections
        .where((s) => s.action.isNotEmpty)
        .map((s) => s.action)
        .toSet();
    for (final key in ['theme', 'text', 'accessibility', 'safety', 'touch']) {
      expect(actions, contains(key));
    }
  });
}
