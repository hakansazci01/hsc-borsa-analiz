// APK güncelleme kontrolü: sunucudaki sürüm ile bu cihazdaki sürümü karşılaştırır.
// Yalnızca bilgi verir; kurulum kullanıcının onayıyla tarayıcıdan yapılır.
import 'dart:convert';
import 'dart:io';

import 'api_base.dart';

class AppUpdate {
  final String version;
  final String apkUrl;
  final int? sizeBytes;

  const AppUpdate(
      {required this.version, required this.apkUrl, this.sizeBytes});
}

/// "1.0.0+2" > "1.0.0+1" (sayısal; eksik parça 0 sayılır).
/// Metin karşılaştırması YAPILMAZ: "1.0.0+10" > "1.0.0+9" doğru olmalı.
bool isNewer(String server, String current) {
  List<int> parcala(String v) => v
      .split(RegExp(r'[.+]'))
      .map((x) => int.tryParse(x.replaceAll(RegExp(r'[^0-9]'), '')) ?? 0)
      .toList();
  final a = parcala(server);
  final b = parcala(current);
  final n = a.length > b.length ? a.length : b.length;
  for (var i = 0; i < n; i++) {
    final x = i < a.length ? a[i] : 0;
    final y = i < b.length ? b[i] : 0;
    if (x != y) return x > y;
  }
  return false;
}

/// Sunucu yanıtını yorumla (saf fonksiyon, test edilebilir).
AppUpdate? parse(String govde,
    {required String current, required String host}) {
  try {
    final d = jsonDecode(govde);
    if (d is! Map || d['ok'] != true) return null;
    final v = str(d['version']);
    if (v.isEmpty || current.isEmpty || !isNewer(v, current)) return null;
    final yol = str(d['apk_url']).isEmpty ? '/apk' : str(d['apk_url']);
    final boyut = d['apk_size'];
    return AppUpdate(
      version: v,
      apkUrl: '${apiBase(host)}$yol',
      sizeBytes: boyut is num ? boyut.toInt() : null,
    );
  } catch (_) {
    return null;
  }
}

String str(Object? v) => v == null ? '' : v.toString();

/// Sunucudan sürüm bilgisini oku; hata/ağ yoksa null (fail-soft).
Future<AppUpdate?> apkGuncellemeKontrol(String host,
    {required String current}) async {
  final client = HttpClient();
  try {
    final req = await client
        .getUrl(Uri.parse('${apiBase(host)}/app/version'))
        .timeout(const Duration(seconds: 5));
    final resp = await req.close().timeout(const Duration(seconds: 5));
    final govde = await utf8.decoder.bind(resp).join();
    return parse(govde, current: current, host: host);
  } catch (_) {
    return null;
  } finally {
    client.close(force: true);
  }
}


/// 1.3 — Sunucudaki min_supported, cihaz sürümünden yüksekse Türkçe uyarı.
/// Ulaşılamayan/bozuk yanıtta null döner (uyarı gösterilmez).
String? minSurumUyarisi(String govde, {required String current}) {
  try {
    final d = jsonDecode(govde);
    if (d is! Map) return null;
    final minD = str(d['min_supported']);
    if (minD.isEmpty || current.isEmpty) return null;
    if (isNewer(minD, current)) {
      return 'Uygulamanın yeni sürümü gerekli (en az $minD).';
    }
    return null;
  } catch (_) {
    return null;
  }
}

/// Sunucudan en düşük sürüm bilgisini oku; ağ yoksa null (uyarı yok).
Future<String?> minSurumKontrol(String host, {required String current}) async {
  final client = HttpClient();
  try {
    final req = await client
        .getUrl(Uri.parse('${apiBase(host)}/app/version'))
        .timeout(const Duration(seconds: 5));
    final resp = await req.close().timeout(const Duration(seconds: 5));
    final govde = await utf8.decoder.bind(resp).join();
    return minSurumUyarisi(govde, current: current);
  } catch (_) {
    return null;
  } finally {
    client.close(force: true);
  }
}
