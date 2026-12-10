// HSC — gerçek uygulama kabuğu testi (şablon sayaç testi kaldırıldı).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:hsc_borsa_analiz/main.dart';

void main() {
  testWidgets('NO-GO başlığı ve kilit görünüyor', (WidgetTester tester) async {
    SharedPreferences.setMockInitialValues({});
    await tester.pumpWidget(const HscApp());
    // ::DEV33 — host yapılandırması ve mobil servisler asenkron yüklenir;
    // sonsuz animasyon (spinner) olduğu için pumpAndSettle DEĞİL, koşula
    // kadar sabit adımlarla pompala.
    final hedef = find.textContaining('CANLI İŞLEM KAPALI');
    for (var i = 0; i < 150 && hedef.evaluate().isEmpty; i++) {
      await tester.pump(const Duration(milliseconds: 100));
    }
    expect(hedef, findsOneWidget);
    expect(find.byIcon(Icons.lock), findsWidgets); // AppBar + DEV36 özet rozeti
    expect(find.byIcon(Icons.shield), findsOneWidget);
    expect(find.textContaining('durum '), findsOneWidget);
    expect(find.textContaining('son doğrulanan: N/A'),
        findsWidgets); // DEV36 rozeti + bağlantı satırı
    // Yeniden dene butonu yalnızca bağlantı kopuksa görünür (koşullu davranış).
  });
}
