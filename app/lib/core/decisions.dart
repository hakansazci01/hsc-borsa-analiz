// Karar denetim izi salt-okunur istemcisi (Meta ::DEV10).
// dart:io HttpClient — ek dependency YOK, Windows symlink sorunu YOK.
// Canlı emir YOK; veri yalnızca okunur, NO-GO korunur.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class Decision {
  final String reasonCode;
  final String fingerprint;
  final String device;
  final String status;
  final String net;

  Decision(
      {required this.reasonCode,
      required this.fingerprint,
      required this.device,
      required this.status,
      required this.net});

  factory Decision.fromJson(Map<String, dynamic> j) => Decision(
        reasonCode: _sv(j['reason_code']),
        fingerprint: _sv(j['fingerprint']),
        device: _sv(j['device']),
        status: _sv(j['status']),
        net: j['net'] == null ? 'N/A' : _sv(j['net']),
      );
}

String _sv(dynamic v) => v == null ? '' : v.toString();

class DecisionClient {
  final String host;
  DecisionClient(this.host);

  Future<List<Decision>> fetch({int limit = 5}) async {
    try {
      final uri = Uri.parse('${apiBase(host)}/decisions?limit=$limit');
      final req = await HttpClient().getUrl(uri);
      final resp = await req.close();
      if (resp.statusCode != 200) return [];
      final body = await utf8.decoder.bind(resp).join();
      final data = jsonDecode(body);
      if (data is! Map<String, dynamic> || data['ok'] != true) return [];
      final rows = data['decisions'];
      if (rows is! List) return [];
      return rows
          .whereType<Map>()
          .map((m) => Decision.fromJson(Map<String, dynamic>.from(m)))
          .toList();
    } catch (_) {
      return []; // fail-closed: ağ yoksa boş liste, donma yok
    }
  }
}
