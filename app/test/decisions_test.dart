// Meta ::DEV10 — karar izi Flutter kontratı (salt okunur, NO-GO).
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/decisions.dart';

void main() {
  test('decision JSON kontratı + fail-closed', () {
    final d = Decision.fromJson({
      'reason_code': 'net<=0: maliyet sonrası kâr yok',
      'fingerprint': '7616cd01c7a6',
      'device': 'masaustu',
      'status': 'NO-GO',
      'net': -287.27,
    });
    expect(d.status, 'NO-GO');
    expect(d.reasonCode, contains('net<=0'));
    expect(d.fingerprint, '7616cd01c7a6');
    expect(d.net, '-287.27');

    final empty = Decision.fromJson({});
    expect(empty.net, 'N/A');
    expect(empty.reasonCode, '');
  });
}
