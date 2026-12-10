// Meta ::DEV38 — hızlı eylemler kontratı (emir YOK, fail-closed).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/accessibility_prefs.dart';
import 'package:hsc_borsa_analiz/core/quick_actions.dart';

void main() {
  test('yalnızca izinli komutlar', () {
    expect(kQuickActions.length, greaterThanOrEqualTo(3));
    for (final a in kQuickActions) {
      expect(isAllowed(a.action), true);
      expect(a.action.toLowerCase().contains('order'), false);
      expect(a.action.toLowerCase().contains('buy'), false);
      expect(a.action.toLowerCase().contains('sell'), false);
    }
    expect(isAllowed('place_order'), false);
    expect(isAllowed('create_order'), false);
    expect(isAllowed('').toString(), 'false');
  });

  testWidgets('hızlı eylem ekran okuyucu etiketi taşır (::DEV59)', (t) async {
    final handle = t.ensureSemantics();
    await t.pumpWidget(MaterialApp(
      home: Scaffold(
        body: accessible(
          label: 'Durum sorgula. Emir değildir, NO-GO korunur.',
          child: const ListTile(title: Text('Durum sorgula')),
        ),
      ),
    ));
    expect(
        find.ancestor(
            of: find.text('Durum sorgula'), matching: find.byType(Semantics)),
        findsWidgets);
    handle.dispose();
  });
}
