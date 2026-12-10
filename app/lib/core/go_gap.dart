// GO açık hesap (Meta ::DEV43) — eşik açığı, GO vermez, salt okunur.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class GoGap {
  final int gapCount;
  final int evidenceEntered;
  final List<String> nextEvidence;

  GoGap(
      {required this.gapCount,
      required this.evidenceEntered,
      required this.nextEvidence});

  factory GoGap.fromJson(Map<String, dynamic> j) {
    final rows = j['next_evidence'];
    return GoGap(
      gapCount: (j['gap_count'] as num?)?.toInt() ?? 0,
      evidenceEntered: (j['evidence_entered'] as num?)?.toInt() ?? 0,
      nextEvidence: rows is List ? rows.map((e) => e.toString()).toList() : [],
    );
  }
}

class GoGapClient {
  final String host;
  GoGapClient(this.host);

  Future<GoGap?> fetch() async {
    try {
      final req =
          await HttpClient().getUrl(Uri.parse('${apiBase(host)}/go-gap'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final data = jsonDecode(await utf8.decoder.bind(resp).join());
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      return GoGap.fromJson(data);
    } catch (_) {
      return null; // fail-closed
    }
  }
}
