// Mobil kopma rehberi (Meta ::DEV65) — Türkçe "ne yapmalı" + tek dokunuş.
import 'package:flutter/material.dart';

import 'accessibility_prefs.dart';
import 'l10n_runtime.dart';

List<String> get kDisconnectSteps => [
      L.tr('Bilgisayar açık ve backend çalışıyor mu? (görev çubuğunu kontrol edin)'),
      L.tr('Telefon ve bilgisayar aynı Wi-Fi ağında mı?'),
      L.tr('Windows Güvenlik Duvarı 8010 portuna izin veriyor mu?'),
      L.tr('Ayar simgesinden PC IP adresini doğrulayın.'),
      L.tr('Ağ değiştiyse (örn. 4G’ye geçtiyseniz) Wi-Fi’ye dönün.'),
    ];

/// Kopuk durumda gösterilir — yalnızca bağlantıyı yeniden dener, emir YOK.
Widget disconnectGuide({required String host, required VoidCallback onRetry}) =>
    accessible(
      label: L.tr('Bağlantı koptu. Türkçe çözüm adımları ve tek dokunuşla '
          'yeniden bağlanma düğmesi. Gerçek emir gönderilmez, NO-GO korunur.'),
      child: Card(
        margin: const EdgeInsets.all(12),
        color: Colors.orange.shade50,
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(L.tr('Bağlantı koptu — ne yapmalısınız?'),
                  style: const TextStyle(fontWeight: FontWeight.bold)),
              const SizedBox(height: 6),
              Text(
                  L.tr('Bekleyen komutlar kuyrukta güvenle saklanır; '
                      'veri kaybı yok, gerçek emir YOK, NO-GO korunur.'),
                  style: const TextStyle(fontSize: 12)),
              const SizedBox(height: 8),
              ...kDisconnectSteps.asMap().entries.map((e) => Text(
                  '${e.key + 1}. ${e.value}',
                  style: const TextStyle(fontSize: 12))),
              const SizedBox(height: 10),
              ElevatedButton.icon(
                icon: const Icon(Icons.refresh),
                label: Text(L.tr('Tek dokunuşla yeniden bağlan')),
                onPressed: onRetry,
              ),
              const SizedBox(height: 4),
              Text('${L.tr('Hedef')}: $host', style: const TextStyle(fontSize: 11)),
            ],
          ),
        ),
      ),
    );
