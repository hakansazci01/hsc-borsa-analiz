// Performans bütçesi paneli (Meta ::DEV57) — salt okunur, GO vermez.
import 'dart:convert';
import 'dart:io';
import 'api_base.dart';

class BudgetPanel {
  final double? verifySeconds;
  final int budgetSeconds;
  final int? pytestCount;
  final int? exeBytes;
  final int? apkBytes;
  final String fingerprint;
  final int breaches;

  BudgetPanel(
      {this.verifySeconds,
      required this.budgetSeconds,
      this.pytestCount,
      this.exeBytes,
      this.apkBytes,
      required this.fingerprint,
      required this.breaches});

  factory BudgetPanel.fromJson(Map<String, dynamic> j) => BudgetPanel(
        verifySeconds: j['verify_seconds'] is num
            ? (j['verify_seconds'] as num).toDouble()
            : null,
        budgetSeconds: (j['budget_seconds'] as num?)?.toInt() ?? 300,
        pytestCount: (j['pytest_count'] as num?)?.toInt(),
        exeBytes: (j['exe_bytes'] as num?)?.toInt(),
        apkBytes: (j['apk_bytes'] as num?)?.toInt(),
        fingerprint: (j['replay_fingerprint'] ?? '').toString(),
        breaches: (j['breaches'] as num?)?.toInt() ?? 0,
      );
}

class BudgetPanelClient {
  final String host;
  BudgetPanelClient(this.host);

  Future<BudgetPanel?> fetch() async {
    try {
      final req = await HttpClient()
          .getUrl(Uri.parse('${apiBase(host)}/performance/panel'));
      final resp = await req.close();
      if (resp.statusCode != 200) return null;
      final data = jsonDecode(await utf8.decoder.bind(resp).join());
      if (data is! Map<String, dynamic> || data['ok'] != true) return null;
      if (data['verdict'] != 'NO-GO' || data['live_allowed'] == true) {
        return null;
      }
      return BudgetPanel.fromJson(data);
    } catch (_) {
      return null; // fail-closed
    }
  }
}
