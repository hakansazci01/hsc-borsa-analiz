import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/host_config.dart';

void main() {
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
