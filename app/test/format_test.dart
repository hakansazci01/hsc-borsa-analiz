// F1 biçim testleri: para, yüzde, tarih ve saat dilimi iki locale için.
import 'package:flutter_test/flutter_test.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:intl/intl.dart';

void main() {
  setUpAll(() async {
    await initializeDateFormatting('tr_TR', null);
    await initializeDateFormatting('en_US', null);
  });

  test('para biçimi locale göre', () {
    final tr = NumberFormat.currency(locale: 'tr_TR', symbol: '₺');
    final en = NumberFormat.currency(locale: 'en_US', symbol: 'TRY ');
    expect(tr.format(1234.56), contains('1.234,56'));
    expect(en.format(1234.56), contains('1,234.56'));
  });

  test('yüzde biçimi locale göre', () {
    final tr = NumberFormat.percentPattern('tr_TR').format(0.1234);
    final en = NumberFormat.percentPattern('en_US').format(0.1234);
    expect(tr.startsWith('%'), isTrue, reason: tr);
    expect(en.endsWith('%'), isTrue, reason: en);
  });

  test('tarih biçimi locale göre farklı', () {
    final d = DateTime(2026, 12, 12, 15, 30);
    final tr = DateFormat.yMd('tr_TR').add_Hm().format(d);
    final en = DateFormat.yMd('en_US').add_Hm().format(d);
    expect(tr, isNot(en));
    expect(tr, contains('12'));
  });

  test('saat dilimi dönüşümü anı korur', () {
    final utc = DateTime.utc(2026, 12, 12, 12, 0);
    final yerel = utc.toLocal();
    expect(yerel.microsecondsSinceEpoch, utc.microsecondsSinceEpoch);
    expect(yerel.timeZoneName.isNotEmpty, isTrue);
  });
}
