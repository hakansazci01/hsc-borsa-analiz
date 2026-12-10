// Meta ::DEV33 — PC IP ayarı kontratı (tek kullanıcı verisi, emir YOK).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/host_config.dart';

void main() {
  test('host normalize / doğrulama / fail-closed', () {
    final a = HostConfig.parse('http://192.168.1.42:8010/');
    expect(a.host, '192.168.1.42');
    expect(a.port, 8010);
    expect(a.baseUrl, 'http://192.168.1.42:8010');
    expect(a.wsUrl, 'ws://192.168.1.42:8010/ws/seq');
    expect(a.valid, true);

    final b = HostConfig.parse('ws://10.0.2.2');
    expect(b.host, '10.0.2.2');
    expect(b.port, 8010);

    // HTTPS tünel (hücresel erişim): şema korunur, varsayılan port 443.
    final t = HostConfig.parse('https://ornek.trycloudflare.com');
    expect(t.host, 'ornek.trycloudflare.com');
    expect(t.port, 443);
    expect(t.scheme, 'https');
    expect(t.baseUrl, 'https://ornek.trycloudflare.com:443');
    expect(t.wsUrl, 'wss://ornek.trycloudflare.com:443/ws/seq');
    expect(t.authority, 'https://ornek.trycloudflare.com:443');
    expect(t.valid, true);

    final bad = HostConfig.parse('  ');
    expect(bad.valid, false);
    final bad2 = HostConfig.parse('192.168.1.1:99999');
    expect(bad2.port, 8010); // geçersiz port → varsayılan
  });
}
