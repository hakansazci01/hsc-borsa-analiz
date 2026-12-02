// Meta ::DEV35 — kurulum kodu Flutter kontratı (kamera YOK).
import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/setup_code.dart';

void main() {
  test('aynı sağlama toplamı ve yuvarlak yol', () {
    final payload = base64Url.encode(utf8.encode('192.168.1.42:8010')).replaceAll('=', '');
    final code = 'HSC1-$payload-${SetupCode.checksum(payload)}';
    expect(code.startsWith('HSC1-'), true);
    expect(SetupCode.decode(code), '192.168.1.42:8010');
    expect(SetupCode.decode('HSC1-$payload-0000'), isNull); // bozuk sağlama
    expect(SetupCode.decode('rastgele'), isNull);
    expect(SetupCode.decode(''), isNull);
  });
}
