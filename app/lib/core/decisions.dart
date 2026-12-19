// Karar denetim izi salt-okunur istemcisi (Meta ::DEV10).
// dart:io HttpClient — ek dependency YOK, Windows symlink sorunu YOK.
// Canlı emir YOK; veri yalnızca okunur, NO-GO korunur. Ağ yoksa son önbellek.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';
import 'offline_cache.dart';

class Decision {
  final String reasonCode;
  final String fingerprint;
  final String device;
  final String status;
  final String net;
  final int seq;
  final int timestamp;

  Decision(
      {required this.reasonCode,
      required this.fingerprint,
      required this.device,
      required this.status,
      required this.net,
      this.seq = 0,
      this.timestamp = 0});

  factory Decision.fromJson(Map<String, dynamic> j) => Decision(
        reasonCode: _sv(j['reason_code']),
        fingerprint: _sv(j['fingerprint']),
        device: _sv(j['device']),
        status: _sv(j['status']),
        net: j['net'] == null ? 'N/A' : _sv(j['net']),
        seq: _intVal(j['seq'] ?? j['id']),
        timestamp: _tsMillis(j['timestamp'] ?? j['ts']),
      );

  CachedDecision toCache() => CachedDecision(
        seq: seq,
        reasonCode: reasonCode,
        fingerprint: fingerprint,
        device: device,
        status: status,
        net: double.tryParse(net) ?? 0.0,
        timestamp: timestamp > 0
            ? timestamp
            : DateTime.now().millisecondsSinceEpoch,
      );

  factory Decision.fromCache(CachedDecision c) => Decision(
        reasonCode: c.reasonCode,
        fingerprint: c.fingerprint,
        device: c.device,
        status: c.status,
        net: c.net == 0 ? 'N/A' : _sv(c.net),
        seq: c.seq,
        timestamp: c.timestamp,
      );
}

String _sv(dynamic v) => v == null ? '' : v.toString();

int _intVal(dynamic v) {
  if (v is num) return v.toInt();
  return int.tryParse('${v ?? ''}') ?? 0;
}

int _tsMillis(dynamic v) {
  if (v is num) {
    final n = v.toDouble();
    return n > 100000000000 ? n.toInt() : (n * 1000).toInt();
  }
  return 0;
}

class DecisionClient {
  final String host;
  DecisionClient(this.host);

  Future<List<Decision>> _cacheOku(int limit) async {
    try {
      final cache = OfflineCacheService();
      await cache.initialize();
      return cache.getDecisions(limit: limit).map(Decision.fromCache).toList();
    } catch (_) {
      return [];
    }
  }

  Future<List<Decision>> fetch({int limit = 5}) async {
    try {
      final uri = Uri.parse('${apiBase(host)}/decisions?limit=$limit');
      final req = await HttpClient().getUrl(uri);
      final resp = await req.close();
      if (resp.statusCode != 200) return _cacheOku(limit);
      final body = await utf8.decoder.bind(resp).join();
      final data = jsonDecode(body);
      if (data is! Map<String, dynamic> || data['ok'] != true) {
        return _cacheOku(limit);
      }
      final rows = data['decisions'];
      if (rows is! List) return _cacheOku(limit);
      final parsed = rows
          .whereType<Map>()
          .map((m) => Decision.fromJson(Map<String, dynamic>.from(m)))
          .toList();
      if (parsed.isNotEmpty) {
        try {
          final cache = OfflineCacheService();
          await cache.initialize();
          await cache.cacheDecisions(parsed.map((d) => d.toCache()).toList());
        } catch (_) {
          // Önbellek yazılamazsa canlı veri yine gösterilir.
        }
      }
      return parsed;
    } catch (_) {
      return _cacheOku(limit); // ağ yoksa son başarılı kararlar
    }
  }
}
