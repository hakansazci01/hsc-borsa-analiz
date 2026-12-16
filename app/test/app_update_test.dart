// APK güncelleme kontrolü testleri (ağ yok).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/app_update.dart';

void main() {
  test('sürüm karşılaştırması sayısal (metin değil)', () {
    expect(isNewer('1.0.0+2', '1.0.0+1'), isTrue);
    expect(isNewer('1.0.0+1', '1.0.0+1'), isFalse);
    expect(isNewer('1.0.0+9', '1.0.0+10'), isFalse); // metin olsa yanlıştı
    expect(isNewer('1.0.1+1', '1.0.0+5'), isTrue);
    expect(isNewer('2.0.0', '1.9.9+9'), isTrue);
    expect(isNewer('', '1.0.0'), isFalse);
  });

  test('parse yalnızca daha yeni sürümü ve ok=true kabul eder', () {
    const govde =
        '{"ok":true,"version":"1.0.0+2","apk_url":"/apk","apk_size":123}';
    final u = parse(govde, current: '1.0.0+1', host: '192.168.1.42:8010');
    expect(u, isNotNull);
    expect(u!.version, '1.0.0+2');
    expect(u.apkUrl, 'http://192.168.1.42:8010/apk');
    expect(u.sizeBytes, 123);
    expect(parse(govde, current: '1.0.0+2', host: 'x'), isNull); // eşit
    expect(parse('{"ok":false}', current: '1.0.0', host: 'x'), isNull);
    expect(parse('bozuk json', current: '1.0.0', host: 'x'), isNull);
    expect(
        parse('{"ok":true}', current: '1.0.0', host: 'x'), isNull); // sürüm yok
  });

  test('min_supported altında Türkçe uyarı, yeterli sürümde yok', () {
    const govde = '{"ok":true,"version":"1.0.1+2","min_supported":"1.0.1"}';
    expect(minSurumUyarisi(govde, current: '1.0.0+2'),
        contains('Uygulamanın yeni sürümü gerekli'));
    expect(minSurumUyarisi(govde, current: '1.0.1+2'), isNull);
    expect(minSurumUyarisi(govde, current: '1.0.2+1'), isNull);
  });

  test('bozuk/eksik sürüm yanıtında uyarı yok (ulaşılamaz gibi)', () {
    expect(minSurumUyarisi('bozuk json', current: '1.0.0'), isNull);
    expect(minSurumUyarisi('{"ok":true}', current: '1.0.0'), isNull);
    expect(minSurumUyarisi('{"ok":true,"min_supported":"2.0.0"}', current: ''),
        isNull);
  });
}
