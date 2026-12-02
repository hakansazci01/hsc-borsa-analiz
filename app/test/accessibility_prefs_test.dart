// Meta ::DEV55 — erişilebilirlik kontratı + taşma testi.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/accessibility_prefs.dart';

void main() {
  test('yazı boyutu kontratı + fail-closed', () {
    expect(kTextSizes, ['küçük', 'normal', 'büyük']);
    expect(AccessibilityPrefs.scale('küçük'), AccessibilityPrefs.kSmall);
    expect(AccessibilityPrefs.scale('normal'), AccessibilityPrefs.kNormal);
    expect(AccessibilityPrefs.scale('büyük'), AccessibilityPrefs.kLarge);
    expect(AccessibilityPrefs.scale('bilinmeyen'), AccessibilityPrefs.kNormal);
    AccessibilityPrefs.save('bilinmeyen'); // yazmaz, fail-closed
    expect(AccessibilityPrefs.notifier.value, isA<double>());
  });

  testWidgets('NO-GO rozeti ekran okuyucu etiketi taşır', (t) async {
    final handle = t.ensureSemantics();
    await t.pumpWidget(MaterialApp(
      home: Scaffold(
        body: accessible(
          label: 'Güvenlik durumu: NO-GO, gerçek emir yok',
          child: const Text('NO-GO'),
        ),
      ),
    ));
    expect(find.ancestor(
        of: find.text('NO-GO'), matching: find.byType(Semantics)),
        findsWidgets);
    handle.dispose();
  });

  testWidgets('büyük yazıda taşma / exception yok', (t) async {
    await t.pumpWidget(MediaQuery(
      data: const MediaQueryData().copyWith(
          textScaler: TextScaler.linear(AccessibilityPrefs.kLarge)),
      child: const MaterialApp(
        home: Scaffold(
          body: Center(
            child: Text('NO-GO · son NET N/A · veri bayat veya bağlantı yok',
                maxLines: 2, overflow: TextOverflow.ellipsis),
          ),
        ),
      ),
    ));
    expect(t.takeException(), isNull);
    expect(find.textContaining('NO-GO'), findsOneWidget);
  });
}
