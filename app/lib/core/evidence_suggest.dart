// Kanıt formu akıllı doldurma (Meta ::DEV51) — önerir, kaydetmez, GO vermez.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

const List<String> kEvidenceCriteria = [
  'DSR ≥ 0.95',
  'PBO < 0.10',
  'OOS NET expectancy > 0',
  'İşlem sayısı ≥ 30',
  'Maks drawdown ≤ %20',
  'Veri taze',
  'Regresyon alarmı yok',
];

class EvidenceSuggestion {
  final Map<String, dynamic> values;

  EvidenceSuggestion({required this.values});

  String text(String key) {
    final v = values[key];
    return v == null ? '' : v.toString();
  }
}

class EvidenceSuggestClient {
  final String host;
  EvidenceSuggestClient(this.host);

  Future<EvidenceSuggestion?> fetch(String criterion) async {
    try {
      final uri = Uri.parse('${apiBase(host)}/evidence/suggest')
          .replace(queryParameters: {'criterion': criterion});
      final req = await HttpClient().getUrl(uri);
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final data = jsonDecode(await utf8.decoder.bind(resp).join());
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      if (data['verdict'] != 'NO-GO' || data['auto_run'] == true) return null;
      if (data['requires_user_confirmation'] != true) return null;
      final s = data['suggestions'];
      if (s is! Map<String, dynamic>) return null;
      return EvidenceSuggestion(values: s);
    } catch (_) {
      return null; // fail-closed
    }
  }
}
