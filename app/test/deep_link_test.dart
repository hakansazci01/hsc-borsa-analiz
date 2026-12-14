// Deep link ile sunucu yapılandırma testleri (ağ yok).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/deep_link_service.dart';
import 'package:hsc_borsa_analiz/core/host_config.dart';

void main() {
  test('connect linki https ve panel adresini taşır', () {
    final link = DeepLinkService.generateConnectLink(
        host: 'ornek.trycloudflare.com',
        port: 443,
        scheme: 'https',
        ui: 'https://panel.trycloudflare.com');
    expect(link, startsWith('hsc://borsa/connect?'));
    expect(link, contains('host=ornek.trycloudflare.com'));
    expect(link, contains('port=443'));
    expect(link, contains('scheme=https'));
    expect(link, contains('ui=https%3A%2F%2Fpanel.trycloudflare.com'));
  });

  test('host config tünel adresini https olarak yorumlar', () {
    final c = HostConfig.parse('https://ornek.trycloudflare.com:443');
    expect(c.scheme, 'https');
    expect(c.port, 443);
    expect(c.host, 'ornek.trycloudflare.com');
    expect(c.secure, isTrue);
    final lan = HostConfig.parse('192.168.1.10:8010');
    expect(lan.scheme, 'http');
    expect(lan.port, 8010);
  });
}
