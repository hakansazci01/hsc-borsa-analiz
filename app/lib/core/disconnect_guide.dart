// Mobil kopma rehberi (Meta ::DEV65) — Türkçe "ne yapmalı" + tek dokunuş.
import 'package:flutter/material.dart';

import 'accessibility_prefs.dart';

const List<String> kDisconnectSteps = [
  'Bilgisayar açık ve backend çalışıyor mu? (görev çubuğunu kontrol edin)',
  'Telefon ve bilgisayar aynı Wi-Fi ağında mı?',
  'Windows Güvenlik Duvarı 8010 portuna izin veriyor mu?',
  'Ayar simgesinden PC IP adresini doğrulayın.',
  'Ağ değiştiyse (örn. 4G’ye geçtiyseniz) Wi-Fi’ye dönün.',
];

/// Kopuk durumda gösterilir — yalnızca bağlantıyı yeniden dener, emir YOK.
Widget disconnectGuide({required String host, required VoidCallback onRetry}) =>
    accessible(
      label: 'Bağlantı koptu. Türkçe çözüm adımları ve tek dokunuşla '
          'yeniden bağlanma düğmesi. Gerçek emir gönderilmez, NO-GO korunur.',
      child: Card(
        margin: const EdgeInsets.all(12),
        color: Colors.orange.shade50,
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text('Bağlantı koptu — ne yapmalısınız?',
                  style: TextStyle(fontWeight: FontWeight.bold)),
              const SizedBox(height: 6),
              const Text(
                  'Bekleyen komutlar kuyrukta güvenle saklanır; '
                  'veri kaybı yok, gerçek emir YOK, NO-GO korunur.',
                  style: TextStyle(fontSize: 12)),
              const SizedBox(height: 8),
              ...kDisconnectSteps.asMap().entries.map((e) => Text(
                  '${e.key + 1}. ${e.value}',
                  style: const TextStyle(fontSize: 12))),
              const SizedBox(height: 10),
              ElevatedButton.icon(
                icon: const Icon(Icons.refresh),
                label: const Text('Tek dokunuşla yeniden bağlan'),
                onPressed: onRetry,
              ),
              const SizedBox(height: 4),
              Text('Hedef: $host', style: const TextStyle(fontSize: 11)),
            ],
          ),
        ),
      ),
    );
