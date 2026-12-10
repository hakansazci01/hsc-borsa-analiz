// Uygulama içi değişim bildirimi (Meta ::DEV16) — push YOK, NO-GO.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class ChangeAlert {
  final List<String> changes;
  final bool hasChange;

  ChangeAlert({required this.changes, required this.hasChange});

  factory ChangeAlert.fromJson(Map<String, dynamic> j) {
    final rows = j['changes'];
    return ChangeAlert(
      changes: rows is List ? rows.map((e) => e.toString()).toList() : [],
      hasChange: j['has_change'] == true,
    );
  }
}

class ChangeClient {
  final String host;
  ChangeClient(this.host);

  Future<ChangeAlert?> fetch() async {
    try {
      final req = await HttpClient()
          .getUrl(Uri.parse('${apiBase(host)}/changes?limit=100'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final body = await utf8.decoder.bind(resp).join();
      final data = jsonDecode(body);
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      return ChangeAlert.fromJson(data);
    } catch (_) {
      return null; // fail-closed
    }
  }
}
