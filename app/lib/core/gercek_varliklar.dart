// GERÇEK VARLIKLAR — Windows Streamlit ve Android aynı /varliklar şeması.
// Salt okunur; emir göndermez. Veri yoksa fail-closed (null).
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class GercekOzet {
  final double nakit;
  final double varlikDegeri;
  final double alisMaliyeti;
  final double acikKz;
  final double gerceklesenKz;
  final double komisyon;
  final double maker;
  final double taker;

  GercekOzet({
    required this.nakit,
    required this.varlikDegeri,
    required this.alisMaliyeti,
    required this.acikKz,
    required this.gerceklesenKz,
    required this.komisyon,
    required this.maker,
    required this.taker,
  });

  factory GercekOzet.fromJson(Map<String, dynamic> j) {
    double d(String k) => j[k] is num ? (j[k] as num).toDouble() : 0.0;
    return GercekOzet(
      nakit: d('nakit_try'),
      varlikDegeri: d('varlik_degeri_try'),
      alisMaliyeti: d('alis_maliyeti_try'),
      acikKz: d('acik_kz_try'),
      gerceklesenKz: d('gerceklesen_kz_try'),
      komisyon: d('odenen_komisyon_try'),
      maker: d('maker'),
      taker: d('taker'),
    );
  }
}

class GercekVarlik {
  final String sembol;
  final double adet;
  final double alisDegeri;
  final double anlikDegeri;
  final double kz;
  final double kzYuzde;

  GercekVarlik({
    required this.sembol,
    required this.adet,
    required this.alisDegeri,
    required this.anlikDegeri,
    required this.kz,
    required this.kzYuzde,
  });

  factory GercekVarlik.fromJson(Map<String, dynamic> j) {
    double d(String k) => j[k] is num ? (j[k] as num).toDouble() : 0.0;
    return GercekVarlik(
      sembol: (j['sembol'] ?? '').toString(),
      adet: d('adet'),
      alisDegeri: d('alis_degeri_try'),
      anlikDegeri: d('anlik_degeri_try'),
      kz: d('kz_try'),
      kzYuzde: d('kz_yuzde'),
    );
  }
}

class GercekVarlikSnapshot {
  final GercekOzet ozet;
  final List<GercekVarlik> varliklar;
  final String zaman;

  GercekVarlikSnapshot({
    required this.ozet,
    required this.varliklar,
    required this.zaman,
  });

  factory GercekVarlikSnapshot.fromJson(Map<String, dynamic> j) {
    final rows = j['varliklar'];
    final o = j['ozet'];
    return GercekVarlikSnapshot(
      ozet: GercekOzet.fromJson(
          o is Map<String, dynamic> ? o : Map<String, dynamic>.from(o ?? {})),
      varliklar: rows is List
          ? rows
              .whereType<Map>()
              .map((m) => GercekVarlik.fromJson(Map<String, dynamic>.from(m)))
              .toList()
          : [],
      zaman: (j['zaman'] ?? '').toString(),
    );
  }
}

class GercekVarlikClient {
  final String host;
  GercekVarlikClient(this.host);

  Future<GercekVarlikSnapshot?> fetch() async {
    try {
      final req =
          await HttpClient().getUrl(Uri.parse('${apiBase(host)}/varliklar'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final body = await utf8.decoder.bind(resp).join();
      final data = jsonDecode(body);
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      return GercekVarlikSnapshot.fromJson(data);
    } catch (_) {
      return null; // fail-closed
    }
  }
}
