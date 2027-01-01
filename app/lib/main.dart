// HSC Borsa Analiz — Flutter tek kod, Windows + Android.
// CANLI İŞLEM KAPALI — NO-GO. Gerçek emir YOK.
import 'dart:async';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'l10n/app_localizations.dart';
import 'core/decisions.dart';
import 'core/health_panel.dart';
import 'core/run_history.dart';
import 'core/suggestions.dart';
import 'core/changes.dart';
import 'core/portfolio.dart';
import 'core/gercek_varliklar.dart';
import 'core/export.dart';
import 'core/risk.dart';
import 'core/weekly.dart';
import 'core/param_versions.dart';
import 'core/regressions.dart';
import 'core/perf.dart';
import 'core/freshness.dart';
import 'core/journal.dart';
import 'core/audit_report.dart';
import 'core/timeframes.dart';
import 'core/suggestions_v2.dart';
import 'package:flutter/services.dart';
import 'package:package_info_plus/package_info_plus.dart';
import 'package:url_launcher/url_launcher.dart';

import 'core/hsc_http.dart';
import 'core/hsc_token.dart';
import 'core/host_config.dart';
import 'core/onboarding.dart';
import 'core/setup_code.dart';
import 'core/status_badge.dart';
import 'core/help_content.dart';
import 'core/quick_actions.dart';
import 'core/report_copy.dart';
import 'core/overview.dart';
import 'core/daily_digest.dart';
import 'core/go_gap.dart';
import 'core/experiment_plan.dart';
import 'core/experiment_log.dart';
import 'core/evidence_suggest.dart';
import 'core/install_bridge.dart';
import 'core/install_wizard.dart';
import 'core/action_feedback.dart';
import 'core/accessibility_prefs.dart';
import 'core/theme_prefs.dart';
import 'core/safety_banner.dart';
import 'core/disconnect_guide.dart';
import 'core/l10n_runtime.dart';
import 'core/touch_targets.dart';
import 'core/activity_badge.dart';
import 'core/global_markets.dart';
import 'core/data_reliability.dart';
import 'core/mobile_auth.dart';
import 'core/acil_durdurma.dart';
import 'core/mobil_onay.dart';
import 'core/mobil_onay_screen.dart';
import 'full_ui_screen.dart';
import 'core/performance_panel.dart';
import 'core/offline_queue.dart';
import 'core/offline_storage.dart';
import 'core/protocol.dart';
import 'core/ws_client.dart';

// Mobile services
import 'core/fcm_service.dart';
import 'core/biometric_auth.dart';
import 'core/offline_cache.dart';
import 'core/deep_link_service.dart';
import 'core/share_service.dart';
import 'core/language_prefs.dart';
import 'core/app_update.dart';
import 'core/chart_replay.dart';
import 'core/chart_service.dart';
import 'core/strategy_builder.dart';
import 'core/widget_bridge.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  // Uzak sunucu kimliği: tüm HttpClient isteklerine oturum token'ı eklenir.
  // Token yoksa davranış değişmez (yerel ağ modu).
  HttpOverrides.global = HscHttpOverrides();
  runApp(const ProviderScope(child: HscApp()));
}

class HscApp extends StatelessWidget {
  final ChannelFactory? wsFactory;

  const HscApp({super.key, this.wsFactory});

  @override
  Widget build(BuildContext context) => ValueListenableBuilder<String>(
        valueListenable: ThemePrefs.notifier,
        builder: (context, themeMode, _) => ValueListenableBuilder<double>(
          valueListenable: AccessibilityPrefs.notifier,
          builder: (context, scale, _) => ValueListenableBuilder<Locale?>(
            valueListenable: LanguagePrefs.notifier,
            builder: (context, loc, _) => MaterialApp(
              locale: loc,
              title: 'HSC Borsa Analiz',
              localizationsDelegates: const [
                AppLocalizations.delegate,
                GlobalMaterialLocalizations.delegate,
                GlobalWidgetsLocalizations.delegate,
                GlobalCupertinoLocalizations.delegate,
              ],
              supportedLocales: AppLocalizations.supportedLocales,
              themeMode: ThemePrefs.mode(themeMode),
              theme:
                  ThemeData(useMaterial3: true, colorSchemeSeed: Colors.teal),
              darkTheme: ThemeData(
                  useMaterial3: true,
                  brightness: Brightness.dark,
                  colorSchemeSeed: Colors.teal),
              builder: (context, child) {
                // Çalışma-zamanı çeviri katmanı: bağlam gerektirmeyen metinler
                // için dili bir kez ayarla (ARB ile aynı seçili locale).
                L.setLocale(Localizations.localeOf(context));
                return MediaQuery(
                    data: MediaQuery.of(context)
                        .copyWith(textScaler: TextScaler.linear(scale)),
                    child: child ?? const SizedBox.shrink());
              },
              home: TerminalScreen(wsFactory: wsFactory),
            ),
          ),
        ),
      );
}

const wsHost = String.fromEnvironment('HSC_WS_HOST', defaultValue: '127.0.0.1');
const wsDevice = String.fromEnvironment('HSC_DEVICE', defaultValue: 'mobil');
// ::DEV92 — hazır APK: derleme anında PC adresi gömülür, ilk açılışta sihirbaz
// gösterilmez. Kullanıcı yine daha sonra Ayarlar'dan adresi değiştirebilir.
const autoSetup = bool.fromEnvironment('HSC_AUTO_SETUP', defaultValue: false);
const targetDevice = wsDevice == 'mobil' ? 'masaüstü' : 'mobil';

class TerminalScreen extends ConsumerStatefulWidget {
  final ChannelFactory? wsFactory;

  const TerminalScreen({super.key, this.wsFactory});

  @override
  ConsumerState<TerminalScreen> createState() => _TerminalScreenState();
}

class _TerminalScreenState extends ConsumerState<TerminalScreen>
    with WidgetsBindingObserver {
  WsClient? _client;
  WsClient get client => _client!;
  set client(WsClient value) => _client = value;
  late final DecisionClient _decisions;
  late final HealthClient _health;
  late final HistoryClient _historyClient;
  late final SuggestionClient _suggestionsClient;
  late final ChangeClient _changeClient;
  late final PortfolioClient _portfolioClient;
  late final GercekVarlikClient _gercekVarlikClient;
  late final ExportClient _exportClient;
  late final RiskClient _riskClient;
  late final WeeklyClient _weeklyClient;
  late final ParamClient _paramClient;
  late final RegressionClient _regressionClient;
  late final PerfClient _perfClient;
  late final FreshnessClient _freshnessClient;
  late final JournalClient _journalClient;
  late final AuditReportClient _reportClient;
  late final TimeframeClient _timeframeClient;
  late final SuggestionV2Client _suggestionsV2Client;
  late final ReportCopyClient _reportCopyClient;
  late final OverviewClient _overviewClient;
  late final DigestClient _digestClient;
  late final GoGapClient _goGapClient;
  late final ExperimentPlanClient _experimentPlanClient;
  late final ExperimentLogClient _experimentLogClient;
  late final EvidenceSuggestClient _evidenceSuggestClient;
  late final InstallBridgeClient _installClient;
  late final BudgetPanelClient _budgetPanelClient;
  late final GlobalMarketsClient _globalMarketsClient;
  late final DataReliabilityClient _dataClient;
  HealthSnapshot? _healthSnapshot;
  GlobalMarkets? _globalMarkets;
  DataReliability? _dataReliability;
  BudgetPanel? _budgetPanel;
  InstallStatus? _installStatus;
  GoGap? _goGap;
  ExperimentPlan? _experimentPlan;
  ExperimentLogSnapshot? _experimentLog;
  DailyDigest? _digest;
  SystemOverview? _overview;
  SuggestionV2? _suggestionsV2;
  TimeframeSnapshot? _timeframes;
  AuditReport? _report;
  List<JournalEntry> _journal = [];
  FreshnessSnapshot? _freshness;
  PerfSnapshot? _perf;
  List<RegressionAlert> _regressions = [];
  List<ParamVersion> _paramVersions = [];
  RiskSnapshot? _risk;
  WeeklySnapshot? _weekly;
  String? _csvExport;
  String _host = wsHost;
  bool _ready = false;
  PortfolioSnapshot? _portfolio;
  GercekVarlikSnapshot? _gercekVarliklar;
  List<HistoryPoint> _history = [];
  List<Suggestion> _suggestions = [];
  ChangeAlert? _changeAlert;
  Timer? _statusTimer;
  int _tick = 0;
  AppUpdate? _update;
  String? _minSurumUyari;
  List<Decision> _decisionRows = [];
  final List<String> log = [];

  Future<void> _loadDecisions() async {
    final rows = await _decisions.fetch();
    if (!mounted) return;
    setState(() => _decisionRows = rows);
  }

  Future<void> _loadHealth() async {
    final h = await _health.fetch();
    if (!mounted) return;
    setState(() => _healthSnapshot = h);
  }

  Future<void> _loadHistory() async {
    final rows = await _historyClient.fetch();
    if (!mounted) return;
    setState(() => _history = rows);
  }

  Future<void> _loadSuggestions() async {
    final rows = await _suggestionsClient.fetch();
    if (!mounted) return;
    setState(() => _suggestions = rows);
  }

  Future<void> _loadChanges() async {
    final alert = await _changeClient.fetch();
    if (!mounted) return;
    setState(() => _changeAlert = alert);
  }

  Future<void> _loadPortfolio() async {
    final p = await _portfolioClient.fetch();
    final g = await _gercekVarlikClient.fetch();
    if (!mounted) return;
    setState(() {
      _portfolio = p;
      _gercekVarliklar = g;
    });
    // Ana ekran widget'ı gerçek değerle beslensin (opsiyonel, hata yutulur).
    final net = _portfolio?.netTotal;
    unawaited(WidgetBridge.update(
      netTotal: net == null ? '₺0.00' : '₺${net.toStringAsFixed(2)}',
      connectionStatus: client.connected ? 'CONNECTED' : 'DISCONNECTED',
    ));
  }

  Future<void> _loadExport() async {
    final csv = await _exportClient.fetchCsv();
    if (!mounted) return;
    setState(() => _csvExport = csv);
  }

  Future<void> _loadRisk() async {
    final r = await _riskClient.fetch();
    if (!mounted) return;
    setState(() => _risk = r);
  }

  Future<void> _loadWeekly() async {
    final w = await _weeklyClient.fetch();
    if (!mounted) return;
    setState(() => _weekly = w);
  }

  Future<void> _loadParams() async {
    final rows = await _paramClient.fetch();
    if (!mounted) return;
    setState(() => _paramVersions = rows);
  }

  Future<void> _loadRegressions() async {
    final rows = await _regressionClient.fetch();
    if (!mounted) return;
    setState(() => _regressions = rows);
  }

  Future<void> _loadPerf() async {
    final p = await _perfClient.fetch();
    if (!mounted) return;
    setState(() => _perf = p);
  }

  Future<void> _loadFreshness() async {
    final f = await _freshnessClient.fetch();
    if (!mounted) return;
    setState(() => _freshness = f);
  }

  Future<void> _loadJournal() async {
    final rows = await _journalClient.fetch();
    if (!mounted) return;
    setState(() => _journal = rows);
  }

  Future<void> _loadReport() async {
    final r = await _reportClient.fetch();
    if (!mounted) return;
    setState(() => _report = r);
  }

  Future<void> _loadTimeframes() async {
    final t = await _timeframeClient.fetch();
    if (!mounted) return;
    setState(() => _timeframes = t);
  }

  Future<void> _loadSuggestionsV2() async {
    final s = await _suggestionsV2Client.fetch();
    if (!mounted) return;
    setState(() => _suggestionsV2 = s);
  }

  Widget _summaryBadgeCard() {
    final badge = SummaryBadge.build(
      connected: client.connected,
      stale: _freshness?.stale ?? true,
      net: _portfolio?.netTotal ?? _history.lastOrNull?.net,
      confirmedAt: client.lastAckAt,
    );
    return accessible(
      label: 'Güvenlik durumu: ${badge.verdict}, son NET ${badge.netText}, '
          '${badge.stale ? 'veri bayat veya bağlantı yok' : 'veri taze'}. '
          'Gerçek alım satım emri yok.',
      child: Card(
        // ::DEV56 — koyu temada yüksek kontrast, NO-GO asla soluk kalmaz.
        color: Theme.of(context).brightness == Brightness.dark
            ? (badge.stale ? Colors.red.shade900 : Colors.green.shade900)
            : (badge.stale ? Colors.red.shade100 : Colors.green.shade100),
        margin: const EdgeInsets.all(12),
        child: ListTile(
          leading: Icon(Icons.lock,
              color: Theme.of(context).brightness == Brightness.dark
                  ? Colors.white
                  : Colors.red),
          title: Text('${badge.verdict} · son NET ${badge.netText}',
              style: TextStyle(
                  fontWeight: FontWeight.bold,
                  color: Theme.of(context).brightness == Brightness.dark
                      ? Colors.white
                      : null)),
          subtitle: Text(badge.detail,
              style: TextStyle(
                  color: Theme.of(context).brightness == Brightness.dark
                      ? Colors.white70
                      : null)),
        ),
      ),
    );
  }

  Widget _gercekVarlikKart() {
    final g = _gercekVarliklar;
    if (g == null) {
      return const Card(
        margin: EdgeInsets.symmetric(horizontal: 12),
        child: ListTile(
          dense: true,
          leading: Icon(Icons.account_balance_wallet, color: Colors.grey),
          title: Text('Varlıklarım — veri yok (fail-closed)'),
          subtitle: Text('Windows /varliklar endpointi okunamadı'),
        ),
      );
    }
    final o = g.ozet;
    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 12),
      child: ListTile(
        dense: true,
        leading: const Icon(Icons.account_balance_wallet, color: Colors.indigo),
        title: Text(
          'Nakit ₺${o.nakit.toStringAsFixed(2)} · Varlık '
          '₺${o.varlikDegeri.toStringAsFixed(2)} · Açık Kar/Zarar '
          '${o.acikKz >= 0 ? '+' : ''}${o.acikKz.toStringAsFixed(2)} ₺',
          style: const TextStyle(fontWeight: FontWeight.bold),
        ),
        subtitle: Text(
          'Alınmış ₺${o.alisMaliyeti.toStringAsFixed(2)} · Gerçekleşen '
          '${o.gerceklesenKz >= 0 ? '+' : ''}${o.gerceklesenKz.toStringAsFixed(2)} ₺ · '
          'Komisyon ₺${o.komisyon.toStringAsFixed(2)} '
          '(maker %${(o.maker * 100).toStringAsFixed(1)} / '
          'taker %${(o.taker * 100).toStringAsFixed(1)}) · ${g.zaman}',
        ),
        trailing: const Icon(Icons.chevron_right),
        onTap: () => fullUiTarget.value = 'varliklarim',
      ),
    );
  }

  Future<bool> _testConnection(HostConfig cfg) async {
    // ::DEV91 — req.close() de zaman aşımına girmeli; aksi halde 'Test et ve
    // başlat' düğmesi testing=true olarak KALICI kilitlenir (ekran #3/3).
    final client = HttpClient();
    try {
      final req = await client
          .getUrl(Uri.parse('${cfg.baseUrl}/health'))
          .timeout(const Duration(seconds: 5));
      final resp = await req.close().timeout(const Duration(seconds: 5));
      await resp.drain<void>();
      return resp.statusCode == 200;
    } catch (e) {
      debugPrint('_testConnection hata (${cfg.baseUrl}): $e');
      return false; // fail-closed: bağlantı yoksa ilerleme YOK
    } finally {
      client.close(force: true);
    }
  }

  Future<void> _loadOverview() async {
    final o = await _overviewClient.fetch();
    if (!mounted) return;
    setState(() => _overview = o);
  }

  Future<void> _loadDigest() async {
    final d = await _digestClient.fetch();
    if (!mounted) return;
    setState(() => _digest = d);
  }

  Future<void> _loadGoGap() async {
    final g = await _goGapClient.fetch();
    if (!mounted) return;
    setState(() => _goGap = g);
  }

  Future<void> _loadExperimentPlan() async {
    final p = await _experimentPlanClient.fetch();
    if (!mounted) return;
    setState(() => _experimentPlan = p);
  }

  Future<void> _loadExperimentLog() async {
    final l = await _experimentLogClient.fetch();
    if (!mounted) return;
    setState(() => _experimentLog = l);
  }

  Future<void> _loadDataReliability() async {
    final d = await _dataClient.fetch();
    if (!mounted) return;
    setState(() => _dataReliability = d);
  }

  Future<void> _loadGlobalMarkets() async {
    final g = await _globalMarketsClient.fetch();
    if (!mounted) return;
    setState(() => _globalMarkets = g);
  }

  Future<void> _loadBudgetPanel() async {
    final p = await _budgetPanelClient.fetch();
    if (!mounted) return;
    setState(() => _budgetPanel = p);
  }

  Future<void> _loadInstallStatus() async {
    final s = await _installClient.fetchStatus();
    if (!mounted) return;
    setState(() => _installStatus = s);
  }

  Future<void> _showInstallDialog() async {
    final phone = TextEditingController(text: '+90 ');
    var target = 'mobile';
    var busy = false;
    var message = '';
    var copyDone = false;
    var smsDone = false;
    InstallLink? link;
    final messenger = ScaffoldMessenger.of(context);
    await showDialog<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
          builder: (ctx, setS) => AlertDialog(
                title: const Text('Kurulum köprüsü · kendini hazırla'),
                content: SingleChildScrollView(
                    child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    safetyBanner(compact: true),
                    const Text(
                        'Bağlantı, süre ve SMS metni otomatik hazırlanır. '
                        'SMS gönderimi ve Android kurulum onayı SİZDE. '
                        'API anahtarı YOK, gerçek emir YOK, NO-GO korunur.',
                        style: TextStyle(fontSize: 12)),
                    RadioGroup<String>(
                      groupValue: target,
                      onChanged: (v) => setS(() => target = v ?? 'mobile'),
                      child: const Column(children: [
                        ListTile(
                            title: Text('Windows → Telefon'),
                            leading: Radio<String>(value: 'mobile')),
                        ListTile(
                            title: Text('Telefon → Windows (izinli komutlar)'),
                            leading: Radio<String>(value: 'windows')),
                      ]),
                    ),
                    TextField(
                        controller: phone,
                        decoration: const InputDecoration(
                            labelText: 'Android cep telefonu',
                            hintText: '+90 5xx xxx xx xx',
                            border: OutlineInputBorder()),
                        keyboardType: TextInputType.phone),
                    const SizedBox(height: 10),
                    ElevatedButton.icon(
                      icon: const Icon(Icons.rocket_launch),
                      label: const Text('Bağlantı oluştur'),
                      onPressed: busy
                          ? null
                          : () async {
                              setS(() {
                                busy = true;
                                message = '';
                                link = null;
                              });
                              final r = await _installClient.create(
                                  target: target, phone: phone.text);
                              if (!mounted || !ctx.mounted) return;
                              setS(() {
                                busy = false;
                                link = r;
                                message = r == null
                                    ? 'Bağlantı kurulamadı — NO-GO'
                                    : 'Hazır: tek kullanımlık, ${r.expiresIn} sn geçerli.';
                              });
                            },
                    ),
                    // ::DEV80 — her işlem dört alanı da gösterir (Windows ile aynı).
                    if (message.isNotEmpty && link == null)
                      ActionFeedbackCard(
                          action: 'install.link', ok: false, detail: message),
                    if (link != null)
                      ActionFeedbackCard(
                          action: 'install.link', detail: message),
                    if (link != null) ...[
                      const SizedBox(height: 10),
                      const Text('Kurulum bağlantısı:',
                          style: TextStyle(
                              fontWeight: FontWeight.bold, fontSize: 12)),
                      SelectableText(link!.url,
                          style: const TextStyle(fontSize: 11)),
                      Row(children: [
                        TextButton.icon(
                          icon: const Icon(Icons.sms),
                          label: const Text('SMS uygulamasında aç'),
                          onPressed: () async {
                            try {
                              final ok = await SmsHandoff.open(link!.smsUri);
                              if (ok && ctx.mounted) setS(() => smsDone = true);
                              if (!ok) {
                                messenger.showSnackBar(const SnackBar(
                                    content: Text(
                                        'SMS uygulaması açılamadı — bağlantıyı kopyalayın')));
                              }
                            } catch (_) {
                              messenger.showSnackBar(const SnackBar(
                                  content: Text(
                                      'SMS devir kullanılamıyor — bağlantıyı kopyalayın')));
                            }
                          },
                        ),
                        TextButton.icon(
                          icon: const Icon(Icons.copy),
                          label: const Text('Kopyala'),
                          onPressed: () async {
                            await Clipboard.setData(
                                ClipboardData(text: link!.url));
                            if (!ctx.mounted) return;
                            setS(() => copyDone = true);
                            messenger.showSnackBar(const SnackBar(
                                content: Text('Bağlantı kopyalandı')));
                          },
                        ),
                      ]),
                      if (copyDone)
                        const ActionFeedbackCard(action: 'install.copy'),
                      if (smsDone)
                        const ActionFeedbackCard(action: 'install.sms'),
                      // ::DEV77 — Windows sihirbazıyla birebir aynı 4 adım ve okunabilir
                      // SMS metni (ham URI / yüzde kodlaması gösterilmez).
                      InstallWizardGuide(smsUri: link!.smsUri),
                      Text('SHA256: ${link!.sha256.substring(0, 12)}…',
                          style: const TextStyle(
                              fontSize: 10, color: Colors.grey)),
                    ],
                  ],
                )),
                actions: [
                  TextButton(
                      onPressed: () => Navigator.pop(ctx),
                      child: const Text('Kapat'))
                ],
              )),
    );
  }

  Future<void> _showExperimentForm() async {
    final run = TextEditingController();
    final cfg = TextEditingController();
    final fp = TextEditingController();
    final net = TextEditingController();
    final dsr = TextEditingController();
    final pbo = TextEditingController();
    final oos = TextEditingController();
    final trades = TextEditingController();
    final dd = TextEditingController();
    var busy = false;
    var message = '';
    var criterion = kEvidenceCriteria.first;
    await showDialog<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
          builder: (ctx, setS) => AlertDialog(
                title: const Text('Deney kanıtı kaydet'),
                content: SingleChildScrollView(
                    child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    safetyBanner(compact: true),
                    const Text(
                        'Yalnızca kanıt kaydı — backtest ÇALIŞTIRILMAZ, NO-GO korunur.',
                        style: TextStyle(fontSize: 12)),
                    DropdownButtonFormField<String>(
                      initialValue: criterion,
                      decoration: const InputDecoration(
                          labelText: 'Eşik seç (alanlar önerilir)',
                          border: OutlineInputBorder()),
                      items: kEvidenceCriteria
                          .map(
                              (c) => DropdownMenuItem(value: c, child: Text(c)))
                          .toList(),
                      onChanged: (v) async {
                        if (v == null) return;
                        setS(() => criterion = v);
                        final s = await _evidenceSuggestClient.fetch(v);
                        if (!mounted || !ctx.mounted) return;
                        if (s == null) {
                          setS(() => message = 'Öneri alınamadı — NO-GO');
                          return;
                        }
                        run.text = s.text('run_id');
                        cfg.text = s.text('config_hash');
                        fp.text = s.text('fingerprint');
                        net.text = s.text('net_after_fee');
                        dsr.text = s.text('dsr');
                        pbo.text = s.text('pbo');
                        oos.text = s.text('oos_expectancy');
                        trades.text = s.text('trades');
                        dd.text = s.text('max_drawdown_pct');
                        setS(() => message =
                            'Alanlar ÖNERİLDİ — kontrol edip onaylayın; '
                                'otomatik çalıştırma YOK');
                      },
                    ),
                    for (final c in [
                      [run, 'Deneme kimliği (run_id)'],
                      [cfg, 'config_hash'],
                      [fp, 'fingerprint'],
                      [net, 'NET (maliyet sonrası)'],
                      [dsr, 'DSR'],
                      [pbo, 'PBO'],
                      [oos, 'OOS NET'],
                      [trades, 'İşlem sayısı'],
                      [dd, 'Maks drawdown %'],
                    ])
                      Padding(
                        padding: const EdgeInsets.only(top: 6),
                        child: TextField(
                            controller: c[0] as TextEditingController,
                            decoration: InputDecoration(
                                labelText: c[1] as String,
                                border: const OutlineInputBorder())),
                      ),
                    if (message.isNotEmpty)
                      Padding(
                          padding: const EdgeInsets.only(top: 8),
                          child: Text(message,
                              style: const TextStyle(
                                  fontSize: 12, color: Colors.teal))),
                  ],
                )),
                actions: [
                  TextButton(
                      onPressed: () => Navigator.pop(ctx),
                      child: const Text('Kapat')),
                  ElevatedButton(
                      onPressed: busy
                          ? null
                          : () async {
                              setS(() => busy = true);
                              double? numOf(TextEditingController c) =>
                                  double.tryParse(
                                      c.text.trim().replaceAll(',', '.'));
                              final evidence = <String, dynamic>{
                                'run_id': run.text,
                                'at': DateTime.now().toIso8601String(),
                                'config_hash': cfg.text,
                                'fingerprint': fp.text,
                                'data_window': {
                                  'symbol': '',
                                  'timeframe': '',
                                  'start': '',
                                  'end': ''
                                },
                                'walk_forward': {
                                  'folds': 0,
                                  'purged_bars': 0,
                                  'embargo_bars': 0
                                },
                                'trials': 0,
                                'net_after_fee': numOf(net),
                                'hodl_delta': null,
                                'dsr': numOf(dsr),
                                'pbo': numOf(pbo),
                                'oos_expectancy': numOf(oos),
                                'trades': numOf(trades),
                                'max_drawdown_pct': numOf(dd),
                                'verdict': 'NO-GO',
                                'live_allowed': false,
                                'auto_run': false,
                                'filled_by': 'mobil',
                                'notes': '',
                                'criterion': criterion,
                              };
                              final r =
                                  await _experimentLogClient.submit(evidence);
                              if (!mounted || !ctx.mounted) return;
                              setS(() {
                                busy = false;
                                message = r == null
                                    ? 'Kayıt alınamadı — NO-GO'
                                    : (r['ok'] == true
                                        ? 'Kanıt kaydedildi: ${r['id']}'
                                        : 'Red: ${r['reason']}');
                              });
                              await _loadExperimentLog();
                            },
                      child: const Text('Kaydet')),
                ],
              )),
    );
  }

  Future<void> _showQuickActions() async {
    var message = '';
    await showModalBottomSheet<void>(
      context: context,
      builder: (ctx) => SafeArea(
        child: StatefulBuilder(
            builder: (ctx, setS) => Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    accessible(
                      label: 'Hızlı eylemler — yalnızca izinli komutlar, '
                          'AL/SAT emri YOK, NO-GO',
                      child: const ListTile(
                          title: Text('Hızlı eylemler',
                              style: TextStyle(fontWeight: FontWeight.bold)),
                          subtitle: Text(
                              'Yalnızca izinli komutlar — AL/SAT emri YOK, NO-GO')),
                    ),
                    ...kQuickActions.map((a) => accessible(
                          label:
                              '${a.title}. ${a.detail} Emir değildir, NO-GO korunur.',
                          child: ListTile(
                            leading: const Icon(Icons.send, color: Colors.teal),
                            title: Text(a.title),
                            subtitle: Text(a.detail,
                                style: const TextStyle(fontSize: 12)),
                            onTap: () async {
                              if (!isAllowed(a.action)) return; // fail-closed
                              await client.send({
                                'type': 'command',
                                'action': a.action,
                                'device': client.device
                              });
                              if (!mounted || !ctx.mounted) return;
                              setS(() => message =
                                  'Komut kuyruğa yazıldı: ${a.title}');
                              Navigator.pop(ctx);
                              setState(() => log.add(
                                  'Komut gönderildi/kuyruğa yazıldı: ${a.title}'));
                            },
                          ),
                        )),
                    if (message.isNotEmpty)
                      Semantics(
                        liveRegion: true,
                        label: message,
                        child: Padding(
                          padding: const EdgeInsets.all(12),
                          child: Text(message,
                              style: const TextStyle(
                                  fontSize: 12, color: Colors.teal)),
                        ),
                      ),
                  ],
                )),
      ),
    );
  }

  Future<void> _showThemeDialog() async {
    var mode = ThemePrefs.load();
    await showDialog<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
          builder: (ctx, setS) => AlertDialog(
                title: const Text('Tema tercihi'),
                content: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Text(
                        'Açık / koyu / otomatik. NO-GO kilidi her temada '
                        'yüksek kontrastta kalır.',
                        style: TextStyle(fontSize: 12)),
                    RadioGroup<String>(
                      groupValue: mode,
                      onChanged: (v) {
                        if (v == null) return;
                        setS(() => mode = v);
                        ThemePrefs.save(v);
                      },
                      child: Column(children: [
                        for (final option in kThemeModes)
                          ListTile(
                            title: Text(
                                option[0].toUpperCase() + option.substring(1)),
                            leading: Radio<String>(value: option),
                          ),
                      ]),
                    ),
                  ],
                ),
                actions: [
                  TextButton(
                      onPressed: () => Navigator.pop(ctx),
                      child: const Text('Kapat'))
                ],
              )),
    );
  }

  Future<void> _showTextSizeDialog() async {
    var mode = AccessibilityPrefs.load();
    await showDialog<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
          builder: (ctx, setS) => AlertDialog(
                title: const Text('Yazı boyutu'),
                content: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Text(
                        'Ekran okuyucu ve büyük yazı için. Seçim anında uygulanır.',
                        style: TextStyle(fontSize: 12)),
                    RadioGroup<String>(
                      groupValue: mode,
                      onChanged: (v) {
                        if (v == null) return;
                        setS(() => mode = v);
                        AccessibilityPrefs.save(v);
                      },
                      child: Column(children: [
                        for (final option in kTextSizes)
                          ListTile(
                            title: Text(
                                option[0].toUpperCase() + option.substring(1)),
                            leading: Radio<String>(value: option),
                          ),
                      ]),
                    ),
                  ],
                ),
                actions: [
                  TextButton(
                      onPressed: () => Navigator.pop(ctx),
                      child: const Text('Kapat'))
                ],
              )),
    );
  }

  Future<void> _showTouchDialog() async {
    final r = audit();
    await showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Erişilebilirlik raporu'),
        content: SingleChildScrollView(
            child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Asgari dokunma hedefi: ${r['min_target_dp']} dp',
                style: const TextStyle(fontWeight: FontWeight.bold)),
            const SizedBox(height: 8),
            ...(r['covered'] as List<String>)
                .map((s) => Text('• $s', style: const TextStyle(fontSize: 12))),
            const SizedBox(height: 8),
            const Text(
                'Semantics etiketleri ve büyük yazıda taşma testleri '
                'aktif. Gerçek emir YOK, NO-GO korunur.',
                style: TextStyle(fontSize: 12)),
          ],
        )),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(ctx), child: const Text('Kapat'))
        ],
      ),
    );
  }

  Future<void> _showSafetyDialog() async {
    await showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Güvenlik bilgisi'),
        content: SingleChildScrollView(
            child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            safetyBanner(compact: true),
            const SizedBox(height: 10),
            const Text('Bu uygulama yalnızca analiz ve izleme yapar. '
                'Gerçek alım-satım emri, para çekme veya hesap erişimi YOK. '
                'Tüm sonuçlar maliyet sonrası NET ve NO-GO kararıdır. '
                'Öneriler asla otomatik uygulanmaz.'),
          ],
        )),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(ctx), child: const Text('Kapat'))
        ],
      ),
    );
  }

  Future<void> _showHelp() async {
    await showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Ne yapabilirim?'),
        content: SizedBox(
          width: double.maxFinite,
          child: ListView.separated(
            shrinkWrap: true,
            itemCount: kHelpSections.length,
            separatorBuilder: (_, __) => const Divider(),
            itemBuilder: (_, i) => Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(kHelpSections[i].title,
                    style: const TextStyle(
                        fontWeight: FontWeight.bold, fontSize: 14)),
                const SizedBox(height: 4),
                Text(kHelpSections[i].body,
                    style: const TextStyle(fontSize: 13)),
                if (kHelpSections[i].action.isNotEmpty)
                  TextButton.icon(
                    icon: const Icon(Icons.tune, size: 16),
                    label: const Text('Ayarı aç'),
                    onPressed: () {
                      final action = kHelpSections[i].action;
                      Navigator.pop(ctx);
                      switch (action) {
                        case 'theme':
                          _showThemeDialog();
                          break;
                        case 'text':
                        case 'accessibility':
                          _showTextSizeDialog();
                          break;
                        case 'safety':
                          _showSafetyDialog();
                          break;
                        case 'touch':
                          _showTouchDialog();
                          break;
                      }
                    },
                  ),
              ],
            ),
          ),
        ),
        actions: [
          TextButton(
              onPressed: () async {
                Navigator.pop(ctx);
                final t = await MobileAuthStore.load();
                if (t != null && await MobileAuthClient(_host).verify(t)) {
                  await _openFullUi(t);
                } else {
                  await _showMobileLogin();
                }
              },
              child: const Text('Tam Windows arayüzü')),
          TextButton(
              onPressed: () => Navigator.pop(ctx), child: const Text('Kapat')),
        ],
      ),
    );
  }

  Future<void> _showOnboarding() async {
    // Gerçek telefonda 127.0.0.1 her zaman yanlıştır: boş başlat, örnek ipucu
    // göster. Kaydedilmiş gerçek adres varsa onu koru.
    final controller =
        TextEditingController(text: _host.startsWith('127.0.0.1') ? '' : _host);
    // Panoda PC ekranından kopyalanmış HSC1 kodu varsa otomatik doldur.
    if (controller.text.trim().isEmpty) {
      try {
        final clip = await Clipboard.getData(Clipboard.kTextPlain);
        final decoded = SetupCode.hostFromClipboard(clip?.text);
        if (decoded != null) controller.text = decoded;
      } catch (_) {
        // pano okunamazsa sessiz geç: kullanıcı elle girebilir
      }
    }
    if (!mounted) {
      return; // pano okuması async: context kullanmadan önce kontrol
    }
    final uiController = TextEditingController();
    try {
      final mevcutUi = await HostConfig.loadUi();
      if (mevcutUi != null) uiController.text = mevcutUi.authority;
    } catch (_) {}
    if (!mounted) return;
    var step = 0;
    var testing = false;
    var message = '';
    await showDialog<void>(
      context: context,
      barrierDismissible: false,
      builder: (ctx) => StatefulBuilder(
          builder: (ctx, setS) => AlertDialog(
                title: Text(step == 0
                    ? '1/3 · Güvenlik'
                    : (step == 1 ? '2/3 · PC adresi' : '3/3 · Bağlantı testi')),
                content: SingleChildScrollView(
                    child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    if (step == 0)
                      const Text(
                          "Bu uygulama PAPER-ONLY'dir: gerçek alım-satım emri GÖNDERMEZ. "
                          'Gördüğünüz tüm sonuçlar maliyet sonrası NET ve NO-GO kararıdır. '
                          'Siz yalnızca izlersiniz; öneriler ASLA otomatik uygulanmaz.',
                          style: TextStyle(fontSize: 14)),
                    if (step == 1) ...[
                      const Text(
                          "Aynı Wi-Fi'deyseniz bilgisayarın LAN IP adresini girin "
                          '(ipconfig). Değilseniz PC tünel adresini girin '
                          '(https://... trycloudflare.com).',
                          style: TextStyle(fontSize: 13)),
                      const SizedBox(height: 10),
                      TextField(
                          controller: controller,
                          onChanged: (_) => setS(() {}),
                          decoration: const InputDecoration(
                              labelText: 'PC IP:port veya https://tünel',
                              hintText: '192.168.1.42:8010',
                              border: OutlineInputBorder()),
                          keyboardType: TextInputType.url),
                      if (HostConfig.parse(controller.text).guvenlikUyarisi !=
                          null)
                        Text(
                            HostConfig.parse(controller.text)
                                .guvenlikUyarisi!,
                            style: const TextStyle(
                                fontSize: 12, color: Colors.orange)),
                      const SizedBox(height: 8),
                      TextButton.icon(
                        icon: const Icon(Icons.content_paste),
                        label: const Text(
                            'Kurulum kodunu yapıştır (kamera gerekmez)'),
                        onPressed: () async {
                          final clip =
                              await Clipboard.getData(Clipboard.kTextPlain);
                          final decoded = SetupCode.decode(clip?.text ?? '');
                          setS(() => message = decoded != null
                              ? 'Kod okundu: $decoded'
                              : 'Geçersiz kurulum kodu — PC ekranındaki HSC1-... kodunu kopyalayın.');
                          if (decoded != null) controller.text = decoded;
                        },
                      ),
                      if (message.isNotEmpty)
                        Text(message,
                            style: const TextStyle(
                                fontSize: 12, color: Colors.teal)),
                      const SizedBox(height: 8),
                      TextField(
                          controller: uiController,
                          decoration: const InputDecoration(
                              labelText: 'Web arayüzü adresi (isteğe bağlı)',
                              hintText: 'https://....trycloudflare.com',
                              helperText:
                                  'Hücresel/tünel kullanıyorsanız panel '
                                  'adresi. Boşsa LAN: http://PC:8501',
                              border: OutlineInputBorder()),
                          keyboardType: TextInputType.url),
                    ],
                    if (step == 2) ...[
                      const Text(
                          'Bağlantıyı test edip bitirin. Başarısızsa IP/port ve '
                          'Windows Güvenlik Duvarı (8010) kontrol edin.',
                          style: TextStyle(fontSize: 13)),
                      const SizedBox(height: 8),
                      if (message.isNotEmpty)
                        Text(message,
                            style: const TextStyle(
                                fontSize: 12, color: Colors.teal)),
                    ],
                  ],
                )),
                actions: [
                  if (step > 0)
                    TextButton(
                        onPressed: () => setS(() => step--),
                        child: const Text('Geri')),
                  if (step < 2)
                    ElevatedButton(
                        onPressed: () {
                          if (step == 1 &&
                              !HostConfig.parse(controller.text).valid) {
                            setS(() => message =
                                'Geçersiz IP/port — örn. 192.168.1.42:8010');
                            return;
                          }
                          setS(() {
                            step++;
                            message = '';
                          });
                        },
                        child: const Text('Devam')),
                  if (step == 2)
                    ElevatedButton(
                        onPressed: testing
                            ? null
                            : () async {
                                setS(() {
                                  testing = true;
                                  message = 'Bağlantı test ediliyor...';
                                });
                                var ok = false;
                                try {
                                  final cfg = HostConfig.parse(controller.text);
                                  ok = cfg.valid &&
                                      await _testConnection(cfg).timeout(
                                          const Duration(seconds: 12),
                                          onTimeout: () => false);
                                  if (ok) {
                                    // Kaydetme de süresiz bekletemez: düğme asla
                                    // "testing" durumunda kilitli kalmaz.
                                    await HostConfig.save(controller.text)
                                        .timeout(const Duration(seconds: 5));
                                    await HostConfig.saveUi(uiController.text)
                                        .timeout(const Duration(seconds: 5));
                                    await Onboarding.complete()
                                        .timeout(const Duration(seconds: 5));
                                  }
                                } catch (e) {
                                  ok = false;
                                  debugPrint('onboarding baglanti hatasi: $e');
                                }
                                if (!mounted) return;
                                if (!ok) {
                                  setS(() {
                                    testing = false;
                                    message =
                                        'Bağlantı kurulamadı — IP/port veya güvenlik duvarını kontrol edin.';
                                  });
                                  return;
                                }
                                Navigator.of(context).pushReplacement(
                                    MaterialPageRoute(
                                        builder: (_) =>
                                            const TerminalScreen()));
                              },
                        child: const Text('Test et ve başlat')),
                ],
              )),
    );
  }

  Future<void> _openFullUi(String token) async {
    if (!mounted) return;
    // ::DEV — token ile giriş yapıldıktan sonra WebSocket istemcisi hâlâ eski
    // (token'sız) bağlantı/backoff durumunda kalabiliyordu → "YENİDEN_DENENİYOR"
    // hatası (403 not upgraded). Token artık HscToken.value'da; hemen yeniden
    // bağlanmayı tetikle. (HscToken değeri _initClients'ta set edilen
    // tokenProvider üzerinden bir sonraki connect'te okunur.)
    try {
      final c = _client;
      if (c != null) {
        c.retryNow();
      } else {
        client.retryNow();
      }
    } catch (_) {
      // istemci henüz yoksa _initClients sonrası normal bağlanır
    }
    await Navigator.of(context).push(MaterialPageRoute(
        builder: (_) => FullUiScreen(host: _host, token: token)));
  }

  /// Dil seçici: cihaz dili yerine kalıcı Türkçe/İngilizce tercih.
  Future<void> _showLanguageDialog() async {
    await showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Dil / Language'),
        content: Column(mainAxisSize: MainAxisSize.min, children: [
          ListTile(
            leading: const Text('🇹🇷'),
            title: const Text('Türkçe'),
            onTap: () {
              LanguagePrefs.save('tr');
              Navigator.pop(ctx);
            },
          ),
          ListTile(
            leading: const Text('🇬🇧'),
            title: const Text('English'),
            onTap: () {
              LanguagePrefs.save('en');
              Navigator.pop(ctx);
            },
          ),
          ListTile(
            leading: const Text('🇩🇪'),
            title: const Text('Deutsch'),
            onTap: () {
              LanguagePrefs.save('de');
              Navigator.pop(ctx);
            },
          ),
          ListTile(
            leading: const Text('🌍'),
            title: const Text('العربية (RTL)'),
            onTap: () {
              LanguagePrefs.save('ar');
              Navigator.pop(ctx);
            },
          ),
        ]),
      ),
    );
  }

  /// Bağlanmamış ekranları gerçek bir menüye bağlar (Araçlar).
  void _showTools() {
    showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      builder: (ctx) => SafeArea(
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          ListTile(
            leading: const Icon(Icons.replay),
            title: const Text('Grafik Oynatma'),
            subtitle: const Text('Geçmiş mumları bar bar oynat'),
            onTap: () async {
              Navigator.pop(ctx);
              try {
                await ChartService().initialize(wsClient: client);
              } catch (_) {}
              if (!mounted) return;
              await Navigator.of(context).push(MaterialPageRoute(
                  builder: (_) => const ReplayScreen(
                      symbol: 'BTC_TRY', timeframe: ChartTimeframe.m15)));
            },
          ),
          ListTile(
            leading: const Icon(Icons.account_tree),
            title: const Text('Strateji Kurucu'),
            subtitle: const Text('Blokları sürükleyerek strateji oluştur'),
            onTap: () {
              Navigator.pop(ctx);
              Navigator.of(context).push(MaterialPageRoute(
                  builder: (_) => const StrategyBuilderScreen()));
            },
          ),
          ListTile(
            leading: const Icon(Icons.alarm),
            title: const Text('Fiyat Alarmları'),
            subtitle: const Text('Alarm yönetimi PC panelindedir'),
            onTap: () => Navigator.pop(ctx),
          ),
          FutureBuilder<bool>(
            future: BiometricAuthService().isBiometricEnabled(),
            builder: (c, snap) {
              final acik = snap.data ?? false;
              final varMi = BiometricAuthService().isAvailable;
              return SwitchListTile(
                secondary: const Icon(Icons.fingerprint),
                title: const Text('Parmak iziyle hızlı aç'),
                subtitle: Text(varMi
                    ? (acik ? 'Açık — açılışta parmak izi istenir' : 'Kapalı')
                    : 'Bu cihazda biyometri yok'),
                value: acik,
                onChanged: !varMi
                    ? null
                    : (v) async {
                        if (v) {
                          await BiometricAuthService().enableBiometric('');
                        } else {
                          await BiometricAuthService().disableBiometric();
                        }
                        if (!ctx.mounted) return;
                        Navigator.pop(ctx);
                        _showTools();
                      },
              );
            },
          ),
        ]),
      ),
    );
  }

  Future<void> _showMobileLogin() async {
    final user = TextEditingController();
    final pass = TextEditingController();
    var busy = false;
    var message =
        'Kullanıcı adı ve şifreniz PC ile aynıdır. Şifre kaydedilmez.';
    final auth = MobileAuthClient(_host);
    // Biyometrik kısayol: yalnızca cihazda kayıtlı oturum anahtarı varsa.
    final biyoVar = BiometricAuthService().isAvailable;
    final kayitliToken = await MobileAuthStore.load();
    if (!mounted) return;
    await showDialog<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
          builder: (ctx, setS) => AlertDialog(
                title: const Text('Giriş yap'),
                content: SingleChildScrollView(
                    child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Text('Paper-only · gerçek emir YOK · NO-GO',
                        style:
                            TextStyle(fontSize: 12, color: Colors.redAccent)),
                    const SizedBox(height: 12),
                    TextField(
                        controller: user,
                        decoration: const InputDecoration(
                            labelText: 'Kullanıcı adı',
                            border: OutlineInputBorder())),
                    const SizedBox(height: 10),
                    TextField(
                        controller: pass,
                        obscureText: true,
                        decoration: const InputDecoration(
                            labelText: 'Şifre', border: OutlineInputBorder())),
                    const SizedBox(height: 8),
                    Text(message,
                        style:
                            const TextStyle(fontSize: 12, color: Colors.grey)),
                    if (_minSurumUyari != null) ...[
                      const SizedBox(height: 8),
                      Text(_minSurumUyari!,
                          style: const TextStyle(
                              fontSize: 12, color: Colors.orange)),
                    ],
                    if (_update != null) ...[
                      const SizedBox(height: 8),
                      Text('Yeni APK sürümü hazır: ${_update!.version}',
                          style: const TextStyle(
                              fontSize: 12, color: Colors.orange)),
                      TextButton.icon(
                        icon: const Icon(Icons.download, size: 18),
                        label: const Text('APK indir'),
                        onPressed: () => launchUrl(Uri.parse(_update!.apkUrl),
                            mode: LaunchMode.externalApplication),
                      ),
                    ],
                    if (biyoVar && kayitliToken != null) ...[
                      const SizedBox(height: 4),
                      TextButton.icon(
                        icon: const Icon(Icons.fingerprint),
                        label: Text(
                            '${BiometricAuthService().biometricTypeName} ile aç'),
                        onPressed: () async {
                          final ok = await BiometricAuthService()
                              .authenticateWithBiometric();
                          if (!ok) return;
                          final token = await MobileAuthStore.load();
                          if (token == null || !mounted || !ctx.mounted) return;
                          Navigator.pop(ctx);
                          await _openFullUi(token);
                        },
                      ),
                    ],
                  ],
                )),
                actions: [
                  TextButton(
                      onPressed: () => Navigator.pop(ctx),
                      child: const Text('İptal')),
                  ElevatedButton(
                      onPressed: busy
                          ? null
                          : () async {
                              setS(() {
                                busy = true;
                                message = 'Giriş yapılıyor...';
                              });
                              final r =
                                  await auth.login(user.text.trim(), pass.text);
                              final token = (r?['token'] ?? '').toString();
                              if (token.isEmpty) {
                                setS(() {
                                  busy = false;
                                  message =
                                      'Giriş başarısız — kullanıcı adı/şifre veya bağlantı kontrol edin.';
                                });
                                return;
                              }
                              await MobileAuthStore.save(token);
                              if (!ctx.mounted) return;
                              Navigator.pop(ctx);
                              await _openFullUi(token);
                            },
                      child: const Text('Giriş yap')),
                ],
              )),
    );
  }

  Future<void> _showConnectionDialog() async {
    final controller = TextEditingController(text: _host);
    // ::DEV — Panel (WebView) adresi: tunnel modunda API tünelinden AYRIDIR
    // (cf tunnel 8010 ve 8501 için farklı URL). Boşsa LAN varsayılanı (PC:8501).
    final uiController = TextEditingController();
    try {
      final mevcutUi = await HostConfig.loadUi();
      if (mevcutUi != null) uiController.text = mevcutUi.authority;
    } catch (_) {}
    var testing = false;
    var message = 'PC IP/port veya https://tünel. Panel adresi boşsa LAN: PC:8501';
    await showDialog<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
          builder: (ctx, setS) => AlertDialog(
                title: const Text('PC bağlantısı / veri girişi'),
                content: SingleChildScrollView(
                    child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                        'Aynı Wi-Fi: bilgisayarın LAN IP adresi (192.168.1.42:8010). '
                        'Hücresel/tünel: https://... trycloudflare.com adresleri '
                        '(API ve panel tüneli genelde farklıdır).',
                        style: TextStyle(fontSize: 13)),
                    const SizedBox(height: 12),
                    TextField(
                        controller: controller,
                        decoration: const InputDecoration(
                            labelText: 'PC IP:port veya API tüneli',
                            hintText: '192.168.1.42:8010',
                            border: OutlineInputBorder()),
                        keyboardType: TextInputType.url),
                    const SizedBox(height: 8),
                    TextField(
                        controller: uiController,
                        decoration: const InputDecoration(
                            labelText: 'Panel (WebView) adresi (isteğe bağlı)',
                            hintText: 'https://....trycloudflare.com',
                            helperText: 'Boşsa LAN: http://PC:8501',
                            border: OutlineInputBorder()),
                        keyboardType: TextInputType.url),
                    const SizedBox(height: 8),
                    Text(message,
                        style:
                            const TextStyle(fontSize: 12, color: Colors.grey)),
                  ],
                )),
                actions: [
                  TextButton(
                      onPressed: () => Navigator.pop(ctx),
                      child: const Text('İptal')),
                  TextButton(
                      onPressed: testing
                          ? null
                          : () async {
                              setS(() => testing = true);
                              final cfg = HostConfig.parse(controller.text);
                              final ok = cfg.valid &&
                                  await _testConnection(cfg).timeout(
                                      const Duration(seconds: 12),
                                      onTimeout: () => false);
                              setS(() {
                                testing = false;
                                message = ok
                                    ? 'Bağlantı OK — kaydedebilirsiniz.'
                                    : 'Bağlantı kurulamadı — IP/port ve Windows Güvenlik Duvarı (8010) kontrol edin.';
                              });
                            },
                      child: const Text('Bağlantıyı test et')),
                  ElevatedButton(
                      onPressed: () async {
                        final cfg = HostConfig.parse(controller.text);
                        if (!cfg.valid) {
                          setS(() => message = 'Geçersiz IP/port.');
                          return;
                        }
                        try {
                          await HostConfig.save(controller.text)
                              .timeout(const Duration(seconds: 5));
                          await HostConfig.saveUi(uiController.text)
                              .timeout(const Duration(seconds: 5));
                        } catch (e) {
                          setS(() => message = 'Kaydedilemedi: $e');
                          return;
                        }
                        if (!mounted) return;
                        Navigator.of(context).pushReplacement(MaterialPageRoute(
                            builder: (_) => const TerminalScreen()));
                      },
                      child: const Text('Kaydet ve bağlan')),
                ],
              )),
    );
  }

  Widget _historyChart() {
    final pts = _history.take(24).toList();
    if (pts.isEmpty) {
      return const Text('Veri yok — fail-closed · NO-GO',
          style: TextStyle(fontSize: 12));
    }
    double maxAbs = 0;
    for (final p in pts) {
      if (p.net.abs() > maxAbs) maxAbs = p.net.abs();
    }
    if (maxAbs <= 0) maxAbs = 1;
    return SizedBox(
      height: 72,
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.end,
        children: [
          for (final p in pts)
            Expanded(
              child: Container(
                margin: const EdgeInsets.symmetric(horizontal: 1),
                height: 4 + 60 * (p.net.abs() / maxAbs),
                color: p.net < 0 ? Colors.redAccent : Colors.teal,
              ),
            ),
        ],
      ),
    );
  }

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    unawaited(_bootstrap());
  }

  /// Pil dostu: uygulama arka plandayken 1 sn'lik yenileme durur; öne
  /// gelince yeniden başlar ve kopmuş WS bağlantısı tazelenir.
  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    final arkaPlan = state == AppLifecycleState.paused ||
        state == AppLifecycleState.inactive ||
        state == AppLifecycleState.detached;
    if (arkaPlan) {
      if (_statusTimer != null) {
        _statusTimer?.cancel();
        _statusTimer = null;
        debugPrint('PIL: arka planda yenileme durduruldu');
      }
    } else if (state == AppLifecycleState.resumed) {
      debugPrint('PIL: one geldi, yenileme yeniden basladi');
      _startStatusTimer();
      // maxAttempts sonrası istemci beklemede kalır (nextRetryMs=null);
      // öne gelince sayacı sıfırlayıp yeniden dene.
      if (!client.connected) client.retryNow();
    }
  }

  void _startStatusTimer() {
    if (_statusTimer != null) return;
    _statusTimer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (!mounted) return;
      setState(() {}); // bağlantı/tazelik rozeti canlı güncellenir
      if (++_tick % 10 == 0) {
        // Bağlantı koptu ve otomatik deneme bırakıldıysa (maxAttempts)
        // 10 sn'de bir yeniden dene: WebView açıkken "Yeniden dene"
        // düğmesi görünmez, kontrol sessizce ölmemeli.
        if (!client.connected && client.nextRetryMs == null) client.retryNow();
        unawaited(_loadDecisions()); // 10 sn'de bir karar izi
        unawaited(_loadHealth()); // ve sağlık paneli
        unawaited(_loadHistory()); // ve run geçmişi grafiği
        unawaited(_loadSuggestions()); // ve parametre önerileri
        unawaited(_loadChanges()); // ve değişim bildirimleri
        unawaited(_loadPortfolio()); // ve çoklu sembol portföy
        unawaited(_loadExport()); // ve CSV dışa aktarma
        unawaited(_loadRisk()); // ve risk metrikleri
        unawaited(_loadWeekly()); // ve haftalık özet
        unawaited(_loadParams()); // ve parametre sürümleri
        unawaited(_loadRegressions()); // ve regresyon alarmları
        unawaited(_loadPerf()); // ve performans profili
        unawaited(_loadFreshness()); // ve veri tazeliği
        unawaited(_loadJournal()); // ve karar defteri
        unawaited(_loadReport()); // ve denetim raporu
        unawaited(_loadOverview()); // ve sistem özeti
        unawaited(_loadDigest()); // ve günün özeti
        unawaited(_loadGoGap()); // ve GO açık hesap
        unawaited(_loadExperimentPlan()); // ve kağıt üstü deney planı
        unawaited(_loadExperimentLog()); // ve kanıt kayıt defteri
        unawaited(_loadInstallStatus()); // ve kurulum token durumları
        unawaited(_loadBudgetPanel()); // ve performans bütçesi
        unawaited(_loadGlobalMarkets()); // ve dünya borsaları
        unawaited(_loadDataReliability()); // ve veri güvenilirliği
        unawaited(_loadTimeframes()); // ve zaman aralıkları
        unawaited(_loadSuggestionsV2()); // ve birleşik öneriler
      }
    });
  }

  Future<void> _bootstrap() async {
    // ::DEV — hazır APK gömülü adresi YALNIZCA ilk kurulumda yazar.
    // Kullanıcı Ayarlar'dan tünel/Tailscale adresi seçmişse güncellemede
    // üzerine yazılmaz (eskiden her açılışta LAN IP'sine geri dönüyordu).
    final _mevcutHost = await HostConfig.load()
        .timeout(const Duration(seconds: 2), onTimeout: () => null);
    if (autoSetup && wsHost != '127.0.0.1' && _mevcutHost == null) {
      try {
        await HostConfig.save('$wsHost:8010');
        await Onboarding.complete();
      } catch (_) {
        // yazılamazsa mevcut ayar korunur; fail-closed
      }
    }
    final saved = await HostConfig.load()
        .timeout(const Duration(seconds: 2), onTimeout: () => null);
    // USB erişilemezse yedek adrese (genel tünel) kendiliğinden geç.
    final yedek = await HostConfig.loadYedek()
        .timeout(const Duration(seconds: 2), onTimeout: () => null);
    final secilen = await HostConfig.secEnIyi(saved, yedek)
        .timeout(const Duration(seconds: 8), onTimeout: () => saved);
    if (secilen != null) _host = secilen.authority;
    // Oturum token'ı WS/HTTP istemcileri OLUŞTURULMADAN önce yüklenmeli:
    // aksi halde ilk bağlantılar token'sız gider (uzak sunucu 403 verir).
    // Dosya okuması yavaş/askıda olsa bile uygulama açılışta takılı kalmaz.
    final savedToken = await MobileAuthStore.load()
        .timeout(const Duration(seconds: 2), onTimeout: () => null);
    _initClients();

    // Arayüz HEMEN hazır: servisler arka planda açılır (spinner'da takılma yok).
    if (mounted) setState(() => _ready = true);

    // Initialize mobile services
    await _initMobileServices();

    if (!mounted) return;
    await _checkForUpdate();
    // ::DEV93 — kullanıcı adı/şifre ZORUNLU; doğrulanmış anahtar varsa doğrudan
    // Windows arayüzünün aynısına (WebView) geçilir.
    final token = savedToken;
    if (token != null && await MobileAuthClient(_host).verify(token)) {
      // Biyometrik kilit açıksa oturum ancak parmak iziyle açılır.
      var biyoGecti = true;
      final biyo = BiometricAuthService();
      if (biyo.isAvailable && await biyo.isBiometricEnabled()) {
        biyoGecti = await biyo.authenticateWithBiometric(
            reason: 'HSC oturumunu açmak için kimliğinizi doğrulayın');
        debugPrint('BIYO: kilit ${biyoGecti ? "acildi" : "reddedildi"}');
      }
      if (biyoGecti) {
        WidgetsBinding.instance.addPostFrameCallback((_) => _openFullUi(token));
      } else {
        WidgetsBinding.instance.addPostFrameCallback((_) => _showMobileLogin());
      }
    } else {
      WidgetsBinding.instance.addPostFrameCallback((_) => _showMobileLogin());
    }
    if (!autoSetup && await Onboarding.needs()) {
      WidgetsBinding.instance.addPostFrameCallback((_) => _showOnboarding());
    }
  }

  Future<void> _checkForUpdate() async {
    try {
      final pi = await PackageInfo.fromPlatform();
      final mevcut = '${pi.version}+${pi.buildNumber}';
      final u = await apkGuncellemeKontrol(_host, current: mevcut);
      final minU = await minSurumKontrol(_host, current: mevcut);
      if (mounted) setState(() { if (u != null) _update = u; _minSurumUyari = minU; });
    } catch (_) {
      // sürüm okunamazsa sessiz geç: güncelleme kontrolü kritik değil
    }
  }

  Future<void> _initMobileServices() async {
    // flutter test ortaminda eklenti kanallari yoktur; baslatma denemesi
    // dakikalarca askida kalir. Testte servisleri acma (uretimde degismez).
    if (Platform.environment['FLUTTER_TEST'] == 'true') return;
    // Her mobil servis BAGIMSIZ acilir: biri basarisiz olsa da (orn. Firebase
    // yapilandirmasi yoksa) uygulama acilis ekraninda takilip kalmaz.
    Future<void> calm(String ad, Future<void> Function() fn,
        {Duration limit = const Duration(seconds: 3)}) async {
      try {
        // Opsiyonel servis açılışı ASLA uygulamayı süresiz bekletmez.
        await fn().timeout(limit);
      } catch (e) {
        debugPrint('$ad init atlandi: $e');
      }
    }

    // Initialize offline cache
    await calm('OfflineCache', () => OfflineCacheService().initialize());

    // Initialize biometric auth
    await calm('Biometric', () => BiometricAuthService().initialize());

    // Initialize FCM
    // FCM yavaş olabilir (Firebase/token): arayüz açılışını BLOKLAMAZ.
    // initialize() kendi içinde hata yakalar; ek timeout timer'ı gerekmez.
    unawaited(FCMService().initialize(wsClient: client));

    // Initialize deep link service
    await calm(
        'DeepLink', () => DeepLinkService().initialize(wsClient: client));

    // Initialize share service
    await calm('Share', () => ShareService().initialize(wsClient: client));

    // Listen for FCM token to send to server when connected
    client.messages.stream.listen((msg) {
      if (msg is Map && msg['type'] == 'ack' && msg['action'] == 'fcm_token') {
        // Token acknowledged by server
      }
    });
  }

  void _initClients() {
    final cfg = HostConfig.parse(_host);
    final wsSema = cfg.secure ? 'wss' : 'ws';
    client = WsClient('$wsSema://${cfg.host}:${cfg.port}/ws/seq',
        device: wsDevice, queue: OfflineQueue(FileQueueStorage()),
        tokenProvider: () => HscToken.value ?? '',
        factory: widget.wsFactory);
    _decisions = DecisionClient(_host);
    _health = HealthClient(_host);
    _historyClient = HistoryClient(_host);
    _suggestionsClient = SuggestionClient(_host);
    _changeClient = ChangeClient(_host);
    _portfolioClient = PortfolioClient(_host);
    _gercekVarlikClient = GercekVarlikClient(_host);
    _exportClient = ExportClient(_host);
    _riskClient = RiskClient(_host);
    _weeklyClient = WeeklyClient(_host);
    _paramClient = ParamClient(_host);
    _regressionClient = RegressionClient(_host);
    _perfClient = PerfClient(_host);
    _freshnessClient = FreshnessClient(_host);
    _journalClient = JournalClient(_host);
    _reportClient = AuditReportClient(_host);
    _timeframeClient = TimeframeClient(_host);
    _suggestionsV2Client = SuggestionV2Client(_host);
    _reportCopyClient = ReportCopyClient(_host);
    _overviewClient = OverviewClient(_host);
    _digestClient = DigestClient(_host);
    _goGapClient = GoGapClient(_host);
    _experimentPlanClient = ExperimentPlanClient(_host);
    _experimentLogClient = ExperimentLogClient(_host);
    _evidenceSuggestClient = EvidenceSuggestClient(_host);
    _installClient = InstallBridgeClient(_host);
    _budgetPanelClient = BudgetPanelClient(_host);
    _globalMarketsClient = GlobalMarketsClient(_host);
    _dataClient = DataReliabilityClient(_host);
    unawaited(_loadBudgetPanel());
    unawaited(_loadGlobalMarkets());
    unawaited(_loadDataReliability());
    unawaited(_loadInstallStatus());
    unawaited(_loadDecisions());
    unawaited(_loadHealth());
    unawaited(_loadHistory());
    unawaited(_loadSuggestions());
    unawaited(_loadChanges());
    unawaited(_loadPortfolio());
    unawaited(_loadExport());
    unawaited(_loadRisk());
    unawaited(_loadWeekly());
    unawaited(_loadParams());
    unawaited(_loadRegressions());
    unawaited(_loadPerf());
    unawaited(_loadFreshness());
    unawaited(_loadJournal());
    unawaited(_loadReport());
    unawaited(_loadOverview());
    unawaited(_loadDigest());
    unawaited(_loadGoGap());
    unawaited(_loadExperimentPlan());
    unawaited(_loadExperimentLog());
    unawaited(_loadTimeframes());
    unawaited(_loadSuggestionsV2());
    client.messages.stream.listen((msg) {
      if (!mounted) return;
      final s = msg.toString();
      setState(() => log.add(s));
      // ::DEV93 — PC'den gelen izinli 'focus_page' komutu telefonda ilgili
      // sayfayı öne getirir (emir değil, salt gezinme).
      if (s.contains('focus_page')) {
        final m = RegExp(r'"target"\s*:\s*"([^"]+)"').firstMatch(s);
        if (m != null) fullUiTarget.value = m.group(1);
      }
      // Map mesajlarında toString() TEK tırnak üretir; yukarıdaki regex
      // yalnızca metin biçimini yakalar. Gerçek WS olayını yapıdan oku.
      if (msg is Map) {
        final yuk = msg['payload'];
        final eylem = (yuk is Map ? yuk['action'] : null) ?? msg['action'];
        final hedef = (yuk is Map ? yuk['target'] : null) ?? msg['target'];
        if (eylem == 'focus_page' && hedef != null && '$hedef'.isNotEmpty) {
          fullUiTarget.value = '$hedef';
        }
      }
    });
    client.connect();
    _startStatusTimer();
  }

  @override
  void dispose() {
    _statusTimer?.cancel();
    // Henüz istemci oluşmadan ağaç yıkılabilir (ör. açılış hatası/test).
    _client?.close();
    FCMService().durdur();
    DeepLinkService().dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (!_ready) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }
    return Scaffold(
      appBar: AppBar(
        title: Text('HSC · $wsDevice → $targetDevice · CANLI İŞLEM KAPALI'),
        actions: [
          Flexible(
              child: SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: Row(mainAxisSize: MainAxisSize.min, children: [
              touchButton(
                icon: Icons.translate,
                label: 'Dil / Language',
                tooltip: 'Dil',
                onPressed: _showLanguageDialog,
              ),
              touchButton(
                icon: Icons.handyman,
                label: 'Araçlar — grafik oynatma ve strateji kurucu',
                tooltip: 'Araçlar',
                onPressed: _showTools,
              ),
              touchButton(
                icon: Icons.brightness_6,
                label: 'Tema ayarı — açık, koyu veya otomatik',
                tooltip: 'Tema',
                onPressed: _showThemeDialog,
              ),
              touchButton(
                icon: Icons.text_fields,
                label: 'Yazı boyutu ayarı',
                tooltip: 'Yazı boyutu',
                onPressed: _showTextSizeDialog,
              ),
              touchButton(
                icon: Icons.help_outline,
                label: 'Ne yapabilirim? Yardım ve ayar kısayolları',
                tooltip: 'Ne yapabilirim?',
                onPressed: _showHelp,
              ),
              touchButton(
                icon: Icons.settings,
                label: 'PC IP / bağlantı ayarı',
                tooltip: 'PC IP / bağlantı ayarı',
                onPressed: _showConnectionDialog,
              ),
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 6),
                child: activityBadge(
                  connected: client.connected,
                  reconnecting: client.reconnecting,
                  lastSync: client.lastAckAt,
                  onTap: _showSafetyDialog,
                ),
              ),
              touchButton(
                icon: Icons.lock,
                label: 'NO-GO güvenlik bilgisi — gerçek emir yok',
                tooltip: 'NO-GO · güvenlik bilgisi',
                color: Colors.redAccent,
                onPressed: _showSafetyDialog,
              ),
            ]),
          )),
        ],
      ),
      body: Column(
        children: [
          safetyBanner(), // ::DEV60 — her ekranda sabit güvenlik uyarısı
          Flexible(
            child: SingleChildScrollView(
              child: Column(
                children: [
                  Card(
                    margin: const EdgeInsets.all(12),
                    color: Colors.teal.shade50,
                    child: ListTile(
                      leading:
                          const Icon(Icons.rocket_launch, color: Colors.teal),
                      title: const Text('Kurulum köprüsü · kendini hazırla',
                          style: TextStyle(fontWeight: FontWeight.bold)),
                      subtitle:
                          const Text('Windows ↔ mobil · tek kullanımlık link · '
                              'SMS ile devir · son onay sizde · NO-GO'),
                      trailing: accessible(
                        label:
                            'Kurulum köprüsünü aç — yalnızca bağlantı hazırlar, '
                            'gerçek emir veya otomatik kurulum yapmaz',
                        child: ConstrainedBox(
                          constraints: const BoxConstraints(
                              minWidth: kMinTouchTarget,
                              minHeight: kMinTouchTarget),
                          child: ElevatedButton.icon(
                            icon: const Icon(Icons.rocket_launch),
                            label: const Text('Yükle'),
                            onPressed: _showInstallDialog,
                          ),
                        ),
                      ),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading:
                          const Icon(Icons.track_changes, color: Colors.teal),
                      title:
                          const Text('Kurulum durumu · tek kullanımlık token'),
                      subtitle: _installStatus == null
                          ? const Text('Veri yok — fail-closed')
                          : Text('${_installStatus!.active} geçerli · '
                              '${_installStatus!.used} kullanıldı · '
                              '${_installStatus!.expired} süresi doldu · NO-GO'),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading:
                          const Icon(Icons.verified_user, color: Colors.teal),
                      title: const Text(
                          'Veri güvenilirliği · tazelik + yeniden deneme'),
                      subtitle: _dataReliability == null
                          ? const Text('Veri yok — fail-closed')
                          : Text(
                              '${_dataReliability!.timeframes} zaman dilimi · '
                              'en fazla ${_dataReliability!.maxDelaySec.toStringAsFixed(0)} sn '
                              'bekleme · ${_dataReliability!.symbolsChecked} sembol, '
                              '${_dataReliability!.problems} sorun · NO-GO'),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading: const Icon(Icons.public, color: Colors.indigo),
                      title: const Text('Dünya borsaları · salt okunur'),
                      subtitle: _globalMarkets == null
                          ? const Text('Veri yok — fail-closed')
                          : Text('${_globalMarkets!.exchangeCount} borsa · '
                              '${_globalMarkets!.symbolCount} sembol · '
                              '${_globalMarkets!.regionCount} bölge · NO-GO'),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading: const Icon(Icons.approval, color: Colors.deepOrange),
                      title: const Text('Mobil onay ve acil durdurma'),
                      subtitle: const Text(
                          'Varsayılan kapalı · oturum + rol gerekir · gerçek emir YOK'),
                      onTap: () => Navigator.of(context).push(MaterialPageRoute(
                          builder: (_) => MobilOnayScreen(host: _host))),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading: const Icon(Icons.speed, color: Colors.blueGrey),
                      title: const Text('Performans bütçesi · salt okunur'),
                      subtitle: _budgetPanel == null
                          ? const Text('Veri yok — fail-closed')
                          : Text(
                              'verify ${_budgetPanel!.verifySeconds?.toStringAsFixed(1) ?? 'N/A'}'
                              '/${_budgetPanel!.budgetSeconds} sn · test '
                              '${_budgetPanel!.pytestCount ?? 'N/A'} · aşım '
                              '${_budgetPanel!.breaches} · NO-GO'),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: Padding(
                      padding: const EdgeInsets.all(10),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text('Acil durdurma · KILL_SWITCH',
                              style: TextStyle(fontWeight: FontWeight.bold)),
                          const SizedBox(height: 6),
                          AcilDurdurmaButonu(
                              client: MobilOnayClient(_host)),
                        ],
                      ),
                    ),
                  ),
                  _summaryBadgeCard(),
                  _gercekVarlikKart(),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading: const Icon(Icons.fact_check,
                          color: Colors.deepOrange),
                      title: const Text('GO açık hesap · NO-GO korunur'),
                      subtitle: _goGap == null
                          ? const Text('Veri yok — fail-closed')
                          : Text('${_goGap!.gapCount} eşik eksik · '
                              'kanıt ${_goGap!.evidenceEntered} (doğrulanmadı) · '
                              '${_goGap!.nextEvidence.take(2).join(', ')}'),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading: const Icon(Icons.science, color: Colors.purple),
                      title:
                          const Text('Deney planı · otomatik çalıştırma YOK'),
                      subtitle: _experimentPlan == null
                          ? const Text('Veri yok — fail-closed')
                          : Text('${_experimentPlan!.experimentCount} deney · '
                              '${_experimentPlan!.totalTrials} deneme · '
                              'kanıt ${_experimentLog?.count ?? 0}'),
                      trailing: IconButton(
                        icon: const Icon(Icons.add_task, color: Colors.purple),
                        tooltip: 'Kanıt kaydet (çalıştırma YOK)',
                        onPressed: _showExperimentForm,
                      ),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading: const Icon(Icons.today, color: Colors.orange),
                      title: const Text("Günün özeti · son 24 saat · NO-GO"),
                      subtitle: _digest == null
                          ? const Text('Veri yok — fail-closed')
                          : Text(
                              '${_digest!.decisions} karar · NO-GO ${_digest!.nogoCount} · '
                              'NET ₺${_digest!.netTotal?.toStringAsFixed(0) ?? 'N/A'} · '
                              'en sık ${_digest!.topReason ?? '—'}'),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading:
                          const Icon(Icons.dashboard, color: Colors.indigo),
                      title: const Text(
                          'Sistem özeti · sağlık/risk/karar/regresyon'),
                      subtitle: _overview == null
                          ? const Text('Veri yok — fail-closed')
                          : Text('tazelik ${_overview!.freshness} · drawdown ₺'
                              '${_overview!.drawdown?.toStringAsFixed(0) ?? 'N/A'} · '
                              'son NET ${_overview!.lastNet?.toStringAsFixed(0) ?? 'N/A'} · '
                              'regresyon ${_overview!.regressions.length}'),
                    ),
                  ),
                  Card(
                    color: Colors.teal.shade50,
                    margin: const EdgeInsets.all(12),
                    child: const Padding(
                      padding: EdgeInsets.all(12),
                      child: Text(
                        'PAPER-ONLY · NO-GO\n'
                        'Bu uygulama gerçek alım-satım emri GÖNDERMEZ. '
                        'Gireceğiniz tek veri, bilgisayarın LAN IP adresidir '
                        '(ayar simgesi → PC IP). Fiyat/analiz verisi bilgisayardan '
                        'otomatik okunur; siz yalnızca izlersiniz.',
                        style: TextStyle(fontSize: 13),
                      ),
                    ),
                  ),
                  ListTile(
                    dense: true,
                    leading: Icon(
                        client.connected ? Icons.cloud_done : Icons.cloud_off,
                        color: client.connected ? Colors.green : Colors.red),
                    trailing: client.connected
                        ? null
                        : TextButton(
                            onPressed: () => client.retryNow(),
                            child: const Text('Yeniden dene'),
                          ),
                    title: Text(
                      '${connectionBadge(connected: client.connected, reconnecting: client.reconnecting)}'
                      ' · PC $_host · durum ${client.healthState}'
                      '${client.nextRetryMs == null ? '' : ' · ${client.nextRetryMs} ms'}',
                      style: const TextStyle(fontWeight: FontWeight.bold),
                    ),
                    subtitle: Text(
                      '${freshnessLabel(client.lastMessageAt)} · '
                      'son doğrulanan: ${client.lastAckSeq ?? 'N/A'} · '
                      'gecikme: ${client.lastLatencyMs?.toStringAsFixed(0) ?? 'N/A'} ms '
                      '(p95 ${client.p95LatencyMs?.toStringAsFixed(0) ?? 'N/A'}) · '
                      'bekleyen: ${client.queue.pendingCount} · '
                      'bayat atılan: ${client.queue.expiredCount}',
                    ),
                  ),
                  if (!client.connected)
                    disconnectGuide(
                      host: _host,
                      onRetry: () => client.retryNow(),
                    ),
                  const Card(
                    margin: EdgeInsets.all(12),
                    child: ListTile(
                      leading: Icon(Icons.shield),
                      title: Text('paper_only · NO-GO'),
                      subtitle: Text(
                          'Gerçek emir gönderilmez; bağlantı koparsa salt okunur.'),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading:
                          const Icon(Icons.monitor_heart, color: Colors.teal),
                      title: const Text('Sağlık paneli · NO-GO'),
                      subtitle: Text(_healthSnapshot == null
                          ? 'Veri yok — fail-closed'
                          : 'gecikme p95 ${_healthSnapshot!.latencyP95} · '
                              'seq ${_healthSnapshot!.headSeq} · '
                              'NO-GO ${_healthSnapshot!.decisionCount} '
                              '(${_healthSnapshot!.topReason.substring(0, _healthSnapshot!.topReason.length.clamp(0, 24))})'),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading:
                          const Icon(Icons.auto_awesome, color: Colors.pink),
                      title:
                          const Text('Öneri v2 · kanıt birleşimi · uygulanmaz'),
                      subtitle: _suggestionsV2 == null
                          ? const Text('Veri yok — fail-closed')
                          : Text('${_suggestionsV2!.count} öneri · '
                              '${_suggestionsV2!.titles.take(1).join('')}'),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading: const Icon(Icons.timeline, color: Colors.blue),
                      title:
                          const Text('Zaman aralıkları · 5m/15m/1h/4h · NO-GO'),
                      subtitle: _timeframes == null || _timeframes!.rows.isEmpty
                          ? const Text('Veri yok — fail-closed')
                          : Text(_timeframes!.rows
                              .map((r) =>
                                  '${r.interval} ${r.net?.toStringAsFixed(1) ?? 'N/A'}')
                              .join(' · ')),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading:
                          const Icon(Icons.description, color: Colors.teal),
                      title: const Text('Denetim raporu · HTML · NO-GO'),
                      subtitle: _report == null
                          ? const Text('Veri yok — fail-closed')
                          : Text(
                              '${_report!.entries} karar · sha ${_report!.sha256}'),
                      trailing: IconButton(
                        icon: const Icon(Icons.copy),
                        tooltip: 'Raporu panoya kopyala',
                        onPressed: () async {
                          final messenger = ScaffoldMessenger.of(context);
                          final text = await _reportCopyClient.fetch();
                          if (!mounted) return;
                          if (text == null) {
                            messenger.showSnackBar(const SnackBar(
                                content: Text('Rapor alınamadı — NO-GO')));
                            return;
                          }
                          await Clipboard.setData(ClipboardData(text: text));
                          if (!mounted) return;
                          messenger.showSnackBar(const SnackBar(
                              content:
                                  Text('Denetim raporu panoya kopyalandı')));
                        },
                      ),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading:
                          const Icon(Icons.menu_book, color: Colors.deepPurple),
                      title:
                          const Text('Karar defteri · gerekçe + kanıt · NO-GO'),
                      subtitle: _journal.isEmpty
                          ? const Text('Kayıt yok — fail-closed')
                          : Text(
                              _journal.first.reason.substring(
                                  0, _journal.first.reason.length.clamp(0, 48)),
                              maxLines: 2),
                    ),
                  ),
                  if (_freshness != null && _freshness!.stale)
                    Card(
                      color: Colors.red.shade100,
                      margin: const EdgeInsets.symmetric(horizontal: 12),
                      child: ListTile(
                        leading: const Icon(Icons.hourglass_disabled,
                            color: Colors.red),
                        title: const Text('VERİ BAYAT · tüm kanıtlar geçersiz'),
                        subtitle: Text(
                            'son doğrulama ${_freshness!.ageSec?.toStringAsFixed(0) ?? '?'} sn önce · NO-GO'),
                      ),
                    ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading: const Icon(Icons.speed, color: Colors.cyan),
                      title:
                          const Text('Performans · render / verify / WS p95'),
                      subtitle: _perf == null
                          ? const Text('Veri yok — fail-closed')
                          : Text(
                              'render ${_perf!.renderLast?.toStringAsFixed(2) ?? '—'} sn · '
                              'verify ${_perf!.verifyLast?.toStringAsFixed(0) ?? '—'} sn · '
                              'WS p95 ${_perf!.p95Ms?.toStringAsFixed(0) ?? 'N/A'} ms · '
                              'aşım ${_perf!.breaches}'),
                    ),
                  ),
                  if (_regressions.isNotEmpty)
                    Card(
                      color: Colors.red.shade100,
                      margin: const EdgeInsets.symmetric(horizontal: 12),
                      child: ListTile(
                        leading:
                            const Icon(Icons.warning_amber, color: Colors.red),
                        title:
                            const Text('Regresyon alarmı · öneri, uygulanmadı'),
                        subtitle: Text(
                            _regressions
                                .map((a) =>
                                    '${a.message} → ${a.rollbackSuggestion}')
                                .join('\n'),
                            maxLines: 3),
                      ),
                    ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading:
                          const Icon(Icons.history, color: Colors.blueGrey),
                      title: const Text(
                          'Parametre sürümleri · kağıt üstü · NO-GO'),
                      subtitle: _paramVersions.isEmpty
                          ? const Text('Sürüm yok — fail-closed')
                          : Text('${_paramVersions.length} sürüm · aktif '
                              '${_paramVersions.first.sha256}'),
                      trailing: _paramVersions.length < 2
                          ? null
                          : IconButton(
                              icon: const Icon(Icons.undo),
                              tooltip: 'Önceki sürüme roll-back (yeni kayıt)',
                              onPressed: () async {
                                final target = _paramVersions[1].version;
                                final ok = await _paramClient.rollback(target);
                                if (!mounted) return;
                                if (ok) unawaited(_loadParams());
                                setState(() => log.add(ok
                                    ? 'Roll-back kaydedildi: v$target'
                                    : 'Roll-back başarısız'));
                              },
                            ),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading:
                          const Icon(Icons.date_range, color: Colors.brown),
                      title: const Text('Haftalık özet · 7 gün · NO-GO'),
                      subtitle: _weekly == null
                          ? const Text('Veri yok — fail-closed')
                          : Text('${_weekly!.decisions} karar · NET ₺'
                              '${_weekly!.netTotal?.toStringAsFixed(2) ?? 'N/A'} · '
                              'risk ${_weekly!.riskFlags.join(', ') == '' ? 'yok' : _weekly!.riskFlags.join(', ')}'),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading:
                          const Icon(Icons.analytics, color: Colors.purple),
                      title: const Text('Risk · drawdown / yoğunlaşma · NO-GO'),
                      subtitle: _risk == null
                          ? const Text('Veri yok — fail-closed')
                          : Text(
                              'max drawdown ₺${_risk!.drawdown.toStringAsFixed(2)} · '
                              'vol ${_risk!.volatility?.toStringAsFixed(2) ?? 'N/A'} · '
                              '${_risk!.topSymbol} %${(_risk!.share * 100).toStringAsFixed(0)}'),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading: const Icon(Icons.download, color: Colors.green),
                      title: const Text('Dışa aktarma · salt okunur CSV'),
                      subtitle: Text(_csvExport == null
                          ? 'Veri yok — fail-closed'
                          : '${_csvExport!.split('\n').length} satır · dosya yazılmaz'),
                      trailing: Wrap(children: [
                        IconButton(
                          icon: const Icon(Icons.refresh),
                          tooltip: 'BTC + ETH gerçek verisiyle yenile',
                          onPressed: () async {
                            final ok = await _portfolioClient.refresh();
                            if (!mounted) return;
                            if (ok) unawaited(_loadPortfolio());
                            setState(() => log.add(ok
                                ? 'Portföy yenilendi (BTC + ETH)'
                                : 'Yenileme başarısız'));
                          },
                        ),
                        if (_csvExport != null)
                          IconButton(
                            icon: const Icon(Icons.copy),
                            onPressed: () => Clipboard.setData(
                                ClipboardData(text: _csvExport!)),
                          ),
                      ]),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading: const Icon(Icons.account_balance_wallet,
                          color: Colors.indigo),
                      title: const Text('Paper portföy · çoklu sembol · NO-GO'),
                      subtitle: _portfolio == null
                          ? const Text('Veri yok — fail-closed')
                          : Text('${_portfolio!.symbols} sembol · NET ₺'
                              '${_portfolio!.netTotal.toStringAsFixed(2)} · '
                              '${_portfolio!.bySymbol.map((s) => s.symbol).join(', ')}'),
                    ),
                  ),
                  if (_changeAlert != null && _changeAlert!.hasChange)
                    Card(
                      color: Colors.orange.shade100,
                      margin: const EdgeInsets.symmetric(horizontal: 12),
                      child: ListTile(
                        leading: const Icon(Icons.notifications_active,
                            color: Colors.deepOrange),
                        title: const Text('Değişim bildirimi · NO-GO'),
                        subtitle: Text(_changeAlert!.changes.take(2).join('\n'),
                            maxLines: 2),
                      ),
                    ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: Padding(
                      padding: const EdgeInsets.all(10),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text('Run geçmişi · NET eğilimi · NO-GO',
                              style: TextStyle(fontWeight: FontWeight.bold)),
                          const SizedBox(height: 6),
                          _historyChart(),
                        ],
                      ),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading: const Icon(Icons.lightbulb_outline,
                          color: Colors.orange),
                      title: const Text(
                          'Parametre önerileri · ASLA otomatik uygulanmaz'),
                      subtitle: _suggestions.isEmpty
                          ? const Text('Öneri yok — fail-closed')
                          : Text(
                              _suggestions
                                  .map((s) => '• ${s.title}')
                                  .join('\n'),
                              maxLines: 3),
                    ),
                  ),
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12),
                    child: ListTile(
                      dense: true,
                      leading:
                          const Icon(Icons.fact_check, color: Colors.amber),
                      title: const Text('Karar denetim izi · NO-GO'),
                      subtitle: _decisionRows.isEmpty
                          ? const Text('Kayıt yok — fail-closed')
                          : Text(
                              _decisionRows
                                  .take(3)
                                  .map((d) =>
                                      '${d.status}: ${d.reasonCode.substring(0, d.reasonCode.length.clamp(0, 32))} '
                                      '· NET ₺${d.net} · fp ${d.fingerprint}')
                                  .join('\n'),
                              maxLines: 3,
                            ),
                    ),
                  ),
                ],
              ),
            ),
          ),
          Expanded(
            child: ListView.builder(
              itemCount: log.length,
              itemBuilder: (_, i) => ListTile(
                dense: true,
                title: Text(log[i], maxLines: 2),
              ),
            ),
          ),
        ],
      ),
      floatingActionButton: accessible(
        label: 'Hızlı eylemleri aç — yalnızca izinli komutlar, emir YOK, NO-GO',
        child: FloatingActionButton(
          onPressed: _showQuickActions,
          tooltip: 'Hızlı eylemler (emir YOK)',
          child: const Icon(Icons.flash_on),
        ),
      ),
    );
  }
}
