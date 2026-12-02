// HSC — gerçek uygulama kabuğu testi (şablon sayaç testi kaldırıldı).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:hsc_borsa_analiz/main.dart';

void main() {
  testWidgets('NO-GO başlığı ve kilit görünüyor', (WidgetTester tester) async {
    await tester.pumpWidget(const HscApp());
    // ::DEV33 — host yapılandırması asenkron yüklenir, kabuk görünene kadar pompala.
    await tester.pump(const Duration(milliseconds: 200));
    expect(find.textContaining('CANLI İŞLEM KAPALI'), findsOneWidget);
    expect(find.byIcon(Icons.lock), findsWidgets); // AppBar + DEV36 özet rozeti
    expect(find.byIcon(Icons.shield), findsOneWidget);
    expect(find.textContaining('durum '), findsOneWidget);
    expect(find.textContaining('son doğrulanan: N/A'), findsWidgets); // DEV36 rozeti + bağlantı satırı
    // Yeniden dene butonu yalnızca bağlantı kopuksa görünür (koşullu davranış).
  });
}
