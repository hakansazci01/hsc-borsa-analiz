// Kurulum kodu çözücü testleri (kamera/pano gerekmez, saf Dart).
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/setup_code.dart';

String kod(String hostPort) {
  final payload = base64Url.encode(utf8.encode(hostPort)).replaceAll('=', '');
  return '$kSetupPrefix$payload-${SetupCode.checksum(payload)}';
}

void main() {
  test('geçerli kod host:port çözer', () {
    expect(SetupCode.decode(kod('10.0.2.2:8010')), '10.0.2.2:8010');
    expect(SetupCode.decode(kod('192.168.1.42:8010')), '192.168.1.42:8010');
    expect(SetupCode.hostFromClipboard(kod('10.0.2.2:8010')), '10.0.2.2:8010');
  });

  test('boş/geçersiz/bozuk kod fail-closed', () {
    expect(SetupCode.hostFromClipboard(null), isNull);
    expect(SetupCode.hostFromClipboard(''), isNull);
    expect(SetupCode.hostFromClipboard('merhaba'), isNull);
    expect(SetupCode.decode('HSC1-abc-0000'), isNull);
    final gecerli = kod('10.0.2.2:8010');
    final bozuk = '${gecerli.substring(0, gecerli.length - 1)}X';
    expect(SetupCode.decode(bozuk), isNull);
  });

  test('port sınırı kontrol edilir', () {
    expect(SetupCode.decode(kod('10.0.2.2:0')), isNull);
    expect(SetupCode.decode(kod('10.0.2.2:70000')), isNull);
    expect(SetupCode.decode(kod(':8010')), isNull);
  });
}
