// ::DEV91 — bağlantı testi takılıp 'Test et ve başlat' düğmesini kilitlemesin.
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/host_config.dart';

void main() {
  test('host doğrulama fail-closed', () {
    expect(HostConfig.parse('192.168.1.122:8010').valid, isTrue);
    expect(HostConfig.parse('').valid, isFalse);
    expect(HostConfig.parse('abc:8010').valid, isTrue); // hostname kabul
    expect(HostConfig.parse('   ').valid, isFalse);
  });

  test('hazır APK: gömülü PC adresi + sihirbaz atlama', () {
    final src = File('lib/main.dart').readAsStringSync();
    expect(src.contains("bool.fromEnvironment('HSC_AUTO_SETUP'"), isTrue);
    expect(src.contains("await HostConfig.save('\$wsHost:8010')"), isTrue);
    expect(src.contains('if (!autoSetup && await Onboarding.needs())'), isTrue);
  });

  test('test_connection zaman aşımı ve fail-closed kodu', () {
    final src = File('lib/main.dart').readAsStringSync();
    expect(
        src.contains('Future<bool> _testConnection(HostConfig cfg)'), isTrue);
    expect(src.contains("req.close().timeout(const Duration(seconds: 5))"),
        isTrue);
    expect(src.contains('client.close(force: true)'), isTrue);
    expect(src.contains('onTimeout: () => false'), isTrue);
  });
}
