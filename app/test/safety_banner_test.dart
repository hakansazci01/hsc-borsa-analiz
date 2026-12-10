// Meta ::DEV60 — sabit güvenlik banner'ı kontratı.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/safety_banner.dart';

void main() {
  testWidgets('PAPER-ONLY / gerçek emir YOK her ekranda görünür', (t) async {
    final handle = t.ensureSemantics();
    await t.pumpWidget(MaterialApp(
      home: Scaffold(body: safetyBanner()),
    ));
    expect(find.textContaining('GERÇEK ALIM-SATIM EMRİ GÖNDERİLMEZ'),
        findsOneWidget);
    expect(find.byType(Semantics), findsWidgets);
    handle.dispose();
  });

  testWidgets('kompakt banner taşma yapmaz', (t) async {
    await t.pumpWidget(MaterialApp(
      home: Scaffold(
          body: SizedBox(width: 240, child: safetyBanner(compact: true))),
    ));
    expect(t.takeException(), isNull);
    expect(find.textContaining('GERÇEK EMİR YOK'), findsOneWidget);
  });
}
