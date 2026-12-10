// ::DEV93 — Android giriş + Windows arayüzü paritesi kontratı.
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

import 'package:hsc_borsa_analiz/core/mobile_auth.dart';

void main() {
  test('istemci fail-closed', () async {
    final c = MobileAuthClient('127.0.0.1:1');
    expect(await c.login('x', 'y'), isNull);
    expect(await c.verify('gecersiz'), isFalse);
  });

  test('anahtar deposu fail-closed', () async {
    final dir =
        '${Directory.systemTemp.path}/hsc_auth_test_${DateTime.now().microsecondsSinceEpoch}';
    expect(await MobileAuthStore.load(dir: dir), isNull);
    await MobileAuthStore.save('token123', dir: dir);
    expect(await MobileAuthStore.load(dir: dir), 'token123');
    await MobileAuthStore.clear(dir: dir);
    expect(await MobileAuthStore.load(dir: dir), isNull);
  });

  test('tam arayüz ve giriş bağlantısı kaynakta', () {
    final main = File('lib/main.dart').readAsStringSync();
    final full = File('lib/full_ui_screen.dart').readAsStringSync();
    expect(main.contains('MobileAuthClient'), isTrue);
    expect(main.contains('_showMobileLogin'), isTrue);
    expect(main.contains('Windows arayüzünün aynısı'), isTrue);
    expect(main.contains('fullUiTarget.value'), isTrue);
    expect(full.contains('WebViewWidget'), isTrue);
    expect(full.contains('CANLI İŞLEM KAPALI'), isTrue);
    expect(
        full.contains('WebViewCookieManager'), isTrue); // anahtar URL'de değil
    expect(full.contains('NavigationDecision.prevent'), isTrue); // whitelist
  });
}
