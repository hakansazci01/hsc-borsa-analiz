// Meta ::DEV68 — canlı aktivite rozeti kontratı.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/activity_badge.dart';

void main() {
  test('durum etiketleri', () {
    expect(
        activityLabel(connected: true, reconnecting: false), contains('BAĞLI'));
    expect(activityLabel(connected: false, reconnecting: false),
        contains('KOPTU'));
    expect(activityLabel(connected: false, reconnecting: true),
        contains('YENİDEN_DENENİYOR'));
    final l = activityLabel(
        connected: true,
        reconnecting: false,
        lastSync: DateTime(2026, 11, 26, 4, 30));
    expect(l, contains('04:30'));
    expect(l, contains('EMİR YOK'));
    expect(l, contains('NO-GO'));
  });

  testWidgets('kopuk rozeti görünür ve taşmaz', (t) async {
    await t.pumpWidget(MediaQuery(
      data:
          const MediaQueryData().copyWith(textScaler: TextScaler.linear(1.15)),
      child: MaterialApp(
        home: Scaffold(
          appBar: AppBar(title: const Text('HSC'), actions: [
            activityBadge(connected: false, reconnecting: false),
          ]),
        ),
      ),
    ));
    expect(find.textContaining('KOPTU'), findsOneWidget);
    expect(t.takeException(), isNull);
  });

  testWidgets('rozete dokunmak güvenlik bilgisini açar', (t) async {
    var taps = 0;
    await t.pumpWidget(MaterialApp(
      home: Scaffold(
        body: activityBadge(
            connected: true, reconnecting: false, onTap: () => taps++),
      ),
    ));
    await t.tap(find.byType(GestureDetector));
    await t.pumpAndSettle();
    expect(taps, 1);
  });
}
