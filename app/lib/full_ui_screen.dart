// ::DEV93/94 — Windows arayüzünün BİREBİR aynısı (Streamlit) Android WebView'de.
// Tüm 30 sayfa, buton ve özellik PC'dekiyle aynıdır. PC'den gelen izinli
// 'focus_page' komutu telefonda ilgili sayfayı öne getirir (emir değil).
// Güvenlik: oturum anahtarı URL'de değil WebView çerezinde; gezinme yalnızca
// PC host'u ile sınırlı (Gemini incelemesi ::DEV94).
import 'package:flutter/material.dart';
import 'package:webview_flutter/webview_flutter.dart';

import 'core/host_config.dart';

final ValueNotifier<String?> fullUiTarget = ValueNotifier<String?>(null);

class FullUiScreen extends StatefulWidget {
  final String host;
  final String token;
  const FullUiScreen({super.key, required this.host, required this.token});

  @override
  State<FullUiScreen> createState() => _FullUiScreenState();
}

class _FullUiScreenState extends State<FullUiScreen> {
  WebViewController? _controller;
  bool _initialized = false;
  bool _loading = true;

  /// Host "ip:port" gelebilir; LAN varsayılanı yalnız IP + 8501'dir.
  String get _hostOnly => HostConfig.parse(widget.host).host;

  // Web arayüzü adresi: ayarlıysa (tünel) o kullanılır, yoksa LAN varsayılanı.
  String _origin = '';
  String _uiHost = '';

  @override
  void initState() {
    super.initState();
    _setup();
    fullUiTarget.addListener(_onTarget);
  }

  Future<void> _setup() async {
    HostConfig uiCfg;
    try {
      final kayitli = await HostConfig.loadUi();
      final yedekUi = await HostConfig.loadYedekUi();
      final secilen = await HostConfig.secEnIyi(kayitli, yedekUi)
          .timeout(const Duration(seconds: 8), onTimeout: () => kayitli);
      uiCfg = secilen ?? HostConfig(host: _hostOnly, port: 8501);
    } catch (_) {
      uiCfg = HostConfig(host: _hostOnly, port: 8501);
    }
    _uiHost = uiCfg.host;
    _origin = uiCfg.baseUrl;
    // Anahtar URL'ye YAZILMAZ; WebView çerezi olarak ayarlanır.
    try {
      final cookies = WebViewCookieManager();
      await cookies.setCookie(WebViewCookie(
        name: 'hsc_token',
        value: widget.token,
        domain: _uiHost,
        path: '/',
      ));
      await cookies.setCookie(WebViewCookie(
        name: 'hsc_device',
        value: 'mobil',
        domain: _uiHost,
        path: '/',
      ));
    } catch (_) {}
    final controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setNavigationDelegate(NavigationDelegate(
        onNavigationRequest: (request) {
          // Sadece arayüz host'una izin ver — token dışarı sızdırılamaz.
          return Uri.parse(request.url).host == _uiHost
              ? NavigationDecision.navigate
              : NavigationDecision.prevent;
        },
        onPageFinished: (_) {
          if (mounted) setState(() => _loading = false);
        },
      ))
      ..loadRequest(Uri.parse('$_origin/?device=mobil'));
    if (!mounted) return;
    setState(() {
      _controller = controller;
      _initialized = true;
    });
  }

  void _onTarget() {
    final page = fullUiTarget.value;
    if (page == null || page.isEmpty) return;
    fullUiTarget.value = null;
    final clean =
        page.replaceFirst(RegExp(r'^/'), '').replaceFirst(RegExp(r'\.py$'), '');
    _controller?.loadRequest(Uri.parse('$_origin/$clean?device=mobil'));
  }

  @override
  void dispose() {
    fullUiTarget.removeListener(_onTarget);
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('HSC · mobil → PC · CANLI İŞLEM KAPALI'),
        actions: [
          IconButton(
            icon: const Icon(Icons.security, color: Colors.redAccent),
            tooltip: 'NO-GO · güvenlik bilgisi',
            onPressed: () => showDialog(
              context: context,
              builder: (_) => const AlertDialog(
                title: Text('Güvenlik'),
                content: Text('Paper-only · gerçek emir gönderilmez · NO-GO'),
              ),
            ),
          ),
        ],
      ),
      body: Stack(children: [
        if (_initialized && _controller != null)
          WebViewWidget(controller: _controller!)
        else
          const Center(child: CircularProgressIndicator()),
        if (_loading && _initialized)
          const Center(child: CircularProgressIndicator()),
      ]),
      floatingActionButton: Padding(
        // Mobil alt menünün üzerine binmesin (Cihaz sekmesine dokunmayı
        // engelliyordu; ölçüldü 2026-12-10).
        padding: const EdgeInsets.only(bottom: 64),
        child: FloatingActionButton(
          tooltip: 'Özet kartlarına dön',
          onPressed: () => Navigator.of(context).pop(),
          child: const Icon(Icons.dashboard),
        ),
      ),
    );
  }
}
