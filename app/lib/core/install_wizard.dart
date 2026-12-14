// Telefona kurulum rehberi — Windows↔Android aynı 4 adım (Meta ::DEV77).
// Ham URL / yüzde kodlaması gösterilmez; salt okunur, emir YOK, NO-GO.
import 'package:flutter/material.dart';

import 'l10n_runtime.dart';

/// Windows sihirbazıyla BİREBİR aynı adımlar (parite kontratı).
List<String> get installWizardSteps => <String>[
      L.tr('1) Aşağıdaki SMS metnini telefonunuza gönderin (veya SMS uygulamasında aç)'),
      L.tr("2) Telefonda bağlantıyı açın ve APK'yı indirin"),
      L.tr('3) Android "Bilinmeyen kaynaklardan yükleme" onayını verin'),
      L.tr('4) Uygulamayı açıp ilk açılışta PC IP adresini girin'),
    ];

/// sms URI'sindeki body alanındaki Türkçe mesajı çözer (fail-closed).
String smsText(String uri) {
  try {
    return Uri.parse(uri).queryParameters['body'] ?? '';
  } catch (_) {
    return '';
  }
}

/// Yalnızca geçerli `sms:` URI'sinden numara döndürür.
String phoneOf(String uri) {
  try {
    final u = Uri.parse(uri);
    if (u.scheme != 'sms' || u.path.isEmpty) return '';
    return u.path;
  } catch (_) {
    return '';
  }
}

class InstallWizardGuide extends StatelessWidget {
  final String smsUri;

  const InstallWizardGuide({super.key, required this.smsUri});

  @override
  Widget build(BuildContext context) {
    final text = smsText(smsUri);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(L.tr('Sıradaki adımlar'),
            style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 12)),
        ...installWizardSteps.map((s) => Padding(
              padding: const EdgeInsets.symmetric(vertical: 4),
              child: Text(s, style: const TextStyle(fontSize: 12)),
            )),
        if (text.isNotEmpty) ...[
          const SizedBox(height: 6),
          Text('${L.tr('Gönderilecek SMS')} (${phoneOf(smsUri)}):',
              style:
                  const TextStyle(fontSize: 11, fontWeight: FontWeight.bold)),
          SelectableText(text, style: const TextStyle(fontSize: 11)),
        ],
        const SizedBox(height: 6),
        Text(L.tr('Son kurulum onayı sizde · gerçek emir YOK · NO-GO'),
            style: const TextStyle(fontSize: 10, color: Colors.grey)),
      ],
    );
  }
}
