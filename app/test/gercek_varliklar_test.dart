import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/gercek_varliklar.dart';

void main() {
  test('gerçek varlık şeması alınmış ve anlık değeri taşır', () {
    final data = jsonDecode('''
    {"ok":true,"zaman":"29.11 16:45",
     "varliklar":[{"sembol":"SOL_TRY","adet":0.028,
       "alis_degeri_try":100.29,"anlik_degeri_try":102.71,
       "kz_try":2.43,"kz_yuzde":2.419}],
     "islemler":[],
     "ozet":{"nakit_try":1535.72,"varlik_degeri_try":102.71,
       "alis_maliyeti_try":100.29,"acik_kz_try":2.43,
       "gerceklesen_kz_try":285.38,"odenen_komisyon_try":12.35,
       "maker":0.001,"taker":0.002}}
    ''') as Map<String, dynamic>;
    final s = GercekVarlikSnapshot.fromJson(data);
    expect(s.varliklar.length, 1);
    expect(s.varliklar.first.sembol, 'SOL_TRY');
    expect(s.varliklar.first.alisDegeri, 100.29);
    expect(s.varliklar.first.anlikDegeri, 102.71);
    expect(s.ozet.nakit, 1535.72);
    expect(s.ozet.taker, 0.002);
  });

  test('boş/hatalı veri fail-closed', () {
    final s = GercekVarlikSnapshot.fromJson({
      'ok': true, 'varliklar': [], 'ozet': {}
    });
    expect(s.varliklar, isEmpty);
    expect(s.ozet.nakit, 0.0);
  });
}
