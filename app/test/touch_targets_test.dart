// Meta ::DEV67 — 48dp dokunma hedefi + Semantics raporu.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/touch_targets.dart';

void main() {
  test('rapor kontratı', () {
    final r = audit();
    expect(r['ok'], true);
    expect(r['verdict'], 'NO-GO');
    expect(r['live_allowed'], false);
    expect(r['min_target_dp'], 48.0);
    expect((r['covered'] as List).length, greaterThanOrEqualTo(8));
  });

  testWidgets('48dp alan + etiket + dokunma', (t) async {
    final handle = t.ensureSemantics();
    var taps = 0;
    await t.pumpWidget(MaterialApp(
      home: Scaffold(
        body: touchButton(
          icon: Icons.settings,
          label: 'Ayarları aç',
          onPressed: () => taps++,
        ),
      ),
    ));
    final box = t.renderObject<RenderBox>(find.byWidgetPredicate(
        (w) => w is ConstrainedBox && w.constraints.minHeight == 48.0));
    expect(box.size.width, greaterThanOrEqualTo(48.0));
    expect(box.size.height, greaterThanOrEqualTo(48.0));
    expect(find.bySemanticsLabel('Ayarları aç'), findsWidgets);
    await t.tap(find.byType(IconButton));
    await t.pumpAndSettle();
    expect(taps, 1);
    handle.dispose();
  });

  testWidgets('büyük yazıda taşma yok', (t) async {
    await t.pumpWidget(MediaQuery(
      data: const MediaQueryData().copyWith(
          textScaler: TextScaler.linear(1.15)),
      child: MaterialApp(
        home: Scaffold(
          body: touchButton(
            icon: Icons.help_outline,
            label: 'Yardımı aç',
            onPressed: () {},
          ),
        ),
      ),
    ));
    expect(t.takeException(), isNull);
  });
}
