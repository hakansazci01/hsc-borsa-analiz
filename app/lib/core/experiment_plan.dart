// Kağıt üstü deney planı (Meta ::DEV44) — salt okunur, otomatik çalıştırma YOK.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class ExperimentPlan {
  final int experimentCount;
  final int totalTrials;
  final bool autoRun;
  final List<String> codes;

  ExperimentPlan(
      {required this.experimentCount,
      required this.totalTrials,
      required this.autoRun,
      required this.codes});

  factory ExperimentPlan.fromJson(Map<String, dynamic> j) {
    final rows = j['experiments'];
    return ExperimentPlan(
      experimentCount: (j['experiment_count'] as num?)?.toInt() ?? 0,
      totalTrials: (j['total_trials'] as num?)?.toInt() ?? 0,
      autoRun: j['auto_run'] == true,
      codes: rows is List
          ? rows
              .map((e) => (e is Map ? e['code'] : '').toString())
              .where((s) => s.isNotEmpty)
              .toList()
          : <String>[],
    );
  }
}

class ExperimentPlanClient {
  final String host;
  ExperimentPlanClient(this.host);

  Future<ExperimentPlan?> fetch() async {
    try {
      final req = await HttpClient()
          .getUrl(Uri.parse('${apiBase(host)}/experiment-plan'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final data = jsonDecode(await utf8.decoder.bind(resp).join());
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      if (data['verdict'] != 'NO-GO' || data['auto_run'] == true) return null;
      return ExperimentPlan.fromJson(data);
    } catch (_) {
      return null; // fail-closed
    }
  }
}
