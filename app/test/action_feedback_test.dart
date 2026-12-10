// Meta + Gemini ::DEV80 — her işlem için geri bildirim kartı (Flutter).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/action_feedback.dart';

void main() {
  test('sözleşme alanları ve NO-GO', () {
    expect(kActionSpecs.length, greaterThanOrEqualTo(8));
    for (final id in kActionSpecs.keys) {
      final c = actionCard(id);
      expect(c.ok, isTrue);
      expect(c.title.isNotEmpty, isTrue);
      expect(c.what.isNotEmpty, isTrue);
      expect(c.how.isNotEmpty, isTrue);
      expect(c.expected.isNotEmpty, isTrue);
      expect(c.result.isNotEmpty, isTrue);
      expect(c.next.isNotEmpty, isTrue);
    }
  });

  test('bilinmeyen işlem ve hata fail-closed', () {
    final bad = actionCard('bilinmeyen');
    expect(bad.ok, isFalse);
    expect(bad.next, contains('NO-GO'));
    final fail = actionCard('install.link', ok: false, detail: 'kurulamadı');
    expect(fail.ok, isFalse);
    expect(fail.result, 'kurulamadı');
  });

  testWidgets('kart dört alanı ve sonucu gösterir', (tester) async {
    await tester.pumpWidget(const MaterialApp(
      home: Scaffold(
          body: ActionFeedbackCard(
              action: 'install.link',
              detail: 'Tek kullanımlık bağlantı hazır.')),
    ));
    expect(find.textContaining('Ne yaptım?'), findsOneWidget);
    expect(find.textContaining('Nasıl?'), findsOneWidget);
    expect(find.textContaining('Beklenen:'), findsOneWidget);
    expect(find.textContaining('Sonuç: Tek kullanımlık'), findsOneWidget);
    expect(find.textContaining('NO-GO'), findsOneWidget);
  });
}
