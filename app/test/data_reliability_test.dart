// Meta + Gemini ::DEV81/82 — veri güvenilirliği Flutter kontratı.
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/data_reliability.dart';

void main() {
  test('politika ve doğrulama birleşir', () {
    final d = DataReliability.fromJson(
      {
        'max_delay_sec': 30,
        'timeframes': ['1m', '5m', '1h'],
        'verdict': 'NO-GO'
      },
      {'checked': 90, 'invalid': [], 'duplicates': [], 'verdict': 'NO-GO'},
    );
    expect(d.timeframes, 3);
    expect(d.maxDelaySec, 30);
    expect(d.symbolsChecked, 90);
    expect(d.problems, 0);
  });

  test('istemci fail-closed', () async {
    expect(await DataReliabilityClient('127.0.0.1:1').fetch(), isNull);
  });
}
