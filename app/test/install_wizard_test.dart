// Meta ::DEV77 — Windows↔Android kurulum rehberi paritesi, salt okunur.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/install_wizard.dart';

void main() {
  final body = 'HSC kurulum bağlantısı (10 dk): '
      'http://192.168.1.42:8010/install/download?t=abc123';
  final uri = 'sms:+905321234567?body=${Uri.encodeComponent(body)}';

  test('SMS metni çözülür, telefon doğrulanır', () {
    expect(smsText(uri), body);
    expect(smsText(uri), isNot(contains('%')));
    expect(phoneOf(uri), '+905321234567');
    expect(smsText('bozuk'), '');
    expect(phoneOf('bozuk'), '');
  });

  test('4 adım Windows sihirbazıyla aynı', () {
    expect(installWizardSteps.length, 4);
    for (var i = 0; i < 4; i++) {
      expect(installWizardSteps[i].startsWith('${i + 1})'), isTrue);
    }
    expect(installWizardSteps.join(' '), contains('APK'));
    expect(installWizardSteps.join(' '), contains('IP'));
  });

  testWidgets('rehber 4 adımı ve okunabilir SMS metnini gösterir',
      (tester) async {
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(
        body: SingleChildScrollView(child: InstallWizardGuide(smsUri: uri)),
      ),
    ));
    expect(find.text('Sıradaki adımlar'), findsOneWidget);
    for (final step in installWizardSteps) {
      expect(find.text(step), findsOneWidget);
    }
    expect(find.text(body), findsOneWidget);
    expect(find.textContaining('+905321234567'), findsOneWidget);
    expect(find.textContaining('NO-GO'), findsOneWidget);
  });
}
