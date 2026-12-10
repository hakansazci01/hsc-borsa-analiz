// Meta ::DEV47 — güvenli kurulum köprüsü Flutter kontratı (son onay kullanıcıda).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/install_bridge.dart';

void main() {
  test('bağlantı kontratı', () {
    final l = InstallLink.fromJson({
      'url': 'http://192.168.1.42:8010/install/download?t=abc.sig',
      'sms_uri': 'sms:+905321234567?body=merhaba',
      'token': 'abc.sig',
      'phone': '+905321234567',
      'target': 'mobile',
      'expires_in': 600,
      'sha256': 'a' * 64,
      'steps': ['SMS gönder', 'Bağlantıyı aç', 'Yükle'],
      'auto_run': false,
      'verdict': 'NO-GO',
      'requires_user_consent': true,
    });
    expect(l.url, contains('/install/download?t='));
    expect(l.smsUri, startsWith('sms:'));
    expect(l.target, 'mobile');
    expect(l.expiresIn, 600);
    expect(l.steps.length, 3);

    final empty = InstallLink.fromJson({});
    expect(empty.url, isEmpty);
    expect(empty.smsUri, isEmpty);
    expect(empty.steps, isEmpty);
  });

  test('durum takibi kontratı', () {
    final s = InstallStatus.fromJson({
      'counts': {'geçerli': 2, 'kullanıldı': 1, 'süresi doldu': 3},
      'total': 6,
      'verdict': 'NO-GO',
      'auto_run': false,
    });
    expect(s.active, 2);
    expect(s.used, 1);
    expect(s.expired, 3);
    expect(s.total, 6);

    final empty = InstallStatus.fromJson({});
    expect(empty.active, 0);
    expect(empty.total, 0);
  });

  test('istemci fail-closed', () async {
    final c = InstallBridgeClient('127.0.0.1:1');
    expect(await c.create(target: 'mobile', phone: '+905321234567'), isNull);
    expect(await c.fetchStatus(), isNull);
  });
}
