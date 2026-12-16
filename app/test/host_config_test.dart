import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/host_config.dart';

void main() {
  group('HostConfig güvenlik uyarısı', () {
    test('http için uyarı var', () {
      final c = HostConfig.parse('192.168.1.42:8010');
      expect(c.scheme, 'http');
      expect(c.guvenlikUyarisi, isNotNull);
      expect(c.guvenlikUyarisi, contains('Şifresiz HTTP'));
    });

    test('https için uyarı yok', () {
      final c = HostConfig.parse('https://tunel.example');
      expect(c.secure, isTrue);
      expect(c.guvenlikUyarisi, isNull);
    });

    test('ws/http eşdeğeri', () {
      expect(HostConfig.parse('ws://10.0.0.5:8010').guvenlikUyarisi, isNotNull);
      expect(HostConfig.parse('wss://x.example').secure, isTrue);
    });

    test('sunucu kapalıyken erisilebilir false (hızlı)', () async {
      final c = HostConfig.parse('127.0.0.1:1');
      final sw = Stopwatch()..start();
      expect(await HostConfig.erisilebilir(c), isFalse);
      expect(sw.elapsed.inSeconds, lessThan(5));
    });

    test('geçersiz host valid değil', () {
      expect(HostConfig.parse('http://').valid, isFalse);
      expect(HostConfig.parse('boşluklu host').valid, isFalse);
    });
  });

  group('HostConfig.secEnIyi', () {
    test('birincil erişilebilirse onu seçer', () async {
      final a = HostConfig.parse('127.0.0.1:18010');
      final b = HostConfig.parse('https://tunel.example:443');
      final sec = await HostConfig.secEnIyi(a, b, kontrol: (c) async => true);
      expect(sec!.authority, a.authority);
    });

    test('birincil erişilemezse yedeği seçer', () async {
      final a = HostConfig.parse('127.0.0.1:18010');
      final b = HostConfig.parse('https://tunel.example:443');
      final sec = await HostConfig.secEnIyi(a, b,
          kontrol: (c) async => c.host == 'tunel.example');
      expect(sec!.host, 'tunel.example');
      expect(sec.scheme, 'https');
      expect(sec.port, 443);
    });

    test('ikisi de erişilemezse birincil döner (fail-closed)', () async {
      final a = HostConfig.parse('127.0.0.1:18010');
      final b = HostConfig.parse('https://tunel.example:443');
      final sec =
          await HostConfig.secEnIyi(a, b, kontrol: (c) async => false);
      expect(sec!.authority, a.authority);
    });

    test('kontrol istisna atarsa güvenli davranır', () async {
      final a = HostConfig.parse('127.0.0.1:18010');
      final sec = await HostConfig.secEnIyi(a, null,
          kontrol: (c) async => throw Exception('x'));
      expect(sec!.authority, a.authority);
    });
  });
}
