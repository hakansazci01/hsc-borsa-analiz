// Meta ::DEV65 — kopma rehberi + tek dokunuşla yeniden bağlanma.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/disconnect_guide.dart';

void main() {
  test('Türkçe adımlar', () {
    expect(kDisconnectSteps.length, greaterThanOrEqualTo(5));
    final all = kDisconnectSteps.join(' ');
    expect(all, contains('Wi-Fi'));
    expect(all, contains('Güvenlik Duvarı'));
    expect(all, contains('IP'));
  });

  testWidgets('tek dokunuş yeniden bağlanır, emir YOK', (t) async {
    var retries = 0;
    await t.pumpWidget(MaterialApp(
      home: Scaffold(
        body: SingleChildScrollView(
          child: disconnectGuide(
            host: '192.168.1.42:8010',
            onRetry: () => retries++,
          ),
        ),
      ),
    ));
    expect(find.textContaining('Bağlantı koptu — ne yapmalısınız?'),
        findsOneWidget);
    expect(find.textContaining('NO-GO korunur'), findsOneWidget);
    await t.tap(find.byIcon(Icons.refresh));
    await t.pumpAndSettle();
    expect(retries, 1);
  });
}
