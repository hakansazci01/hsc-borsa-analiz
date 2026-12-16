// P0-66 — Mobil emir onayı ve acil durdurma ekranı (Türkçe, fail-closed).
import 'package:flutter/material.dart';

import 'mobil_onay.dart';

class MobilOnayScreen extends StatefulWidget {
  final String host;
  final MobilOnayClient? client;
  const MobilOnayScreen({super.key, required this.host, this.client});

  @override
  State<MobilOnayScreen> createState() => _MobilOnayScreenState();
}

class _MobilOnayScreenState extends State<MobilOnayScreen> {
  late final MobilOnayClient _client;
  List<Map<String, dynamic>> _items = [];
  Map<String, dynamic> _gate = const {};
  bool _kill = false;
  bool _mesgul = false;
  bool _yukleniyor = true;
  String? _hata;
  String? _bilgi;

  @override
  void initState() {
    super.initState();
    _client = widget.client ?? MobilOnayClient(widget.host);
    _yukle();
  }

  static String _durumMetni(String s) {
    switch (s) {
      case 'bekliyor':
        return 'Bekliyor';
      case 'onaylandi':
        return 'Onaylandı';
      case 'reddedildi':
        return 'Reddedildi';
      default:
        return s.isEmpty ? 'Bilinmiyor' : s;
    }
  }

  Future<void> _yukle() async {
    setState(() {
      _yukleniyor = true;
      _hata = null;
    });
    final r = await _client.list();
    if (!mounted) return;
    setState(() {
      _yukleniyor = false;
      if (r.ok) {
        final raw = r.data['proposals'];
        _items = raw is List
            ? raw.whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList()
            : [];
        final g = r.data['gate'];
        _gate = g is Map ? Map<String, dynamic>.from(g) : const {};
        _kill = r.data['kill_switch'] == true;
      } else {
        _hata = r.mesaj;
        _items = [];
      }
    });
  }

  Future<void> _onayla(String id) async {
    if (_mesgul) return;
    setState(() => _mesgul = true);
    try {
      final r = await _client.approve(id);
      if (!mounted) return;
      setState(() {
        _hata = r.ok ? null : r.mesaj;
        _bilgi = r.ok
            ? (r.data['real_sent'] == true
                ? 'Onaylandı: gerçek emir gönderildi.'
                : 'Onaylandı: gerçek emir kapalı — kağıt akışı tetiklendi.')
            : null;
      });
      await _yukle();
    } finally {
      if (mounted) setState(() => _mesgul = false);
    }
  }

  Future<void> _reddet(String id) async {
    if (_mesgul) return;
    setState(() => _mesgul = true);
    try {
      final r = await _client.reject(id);
      if (!mounted) return;
      setState(() {
        _hata = r.ok ? null : r.mesaj;
        _bilgi = r.ok ? 'Öneri reddedildi.' : null;
      });
      await _yukle();
    } finally {
      if (mounted) setState(() => _mesgul = false);
    }
  }

  Future<void> _acilDurdur() async {
    final onay = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Acil durdurma'),
        content: const Text(
            'KILL_SWITCH yazılacak ve açık emirler iptal edilmeye çalışılacak. '
            'Emin misiniz?'),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(ctx, false),
              child: const Text('Vazgeç')),
          FilledButton(
              onPressed: () => Navigator.pop(ctx, true),
              child: const Text('Durdur')),
        ],
      ),
    );
    if (onay != true) return;
    final r = await _client.killSwitch();
    if (!mounted) return;
    if (!r.ok) {
      setState(() {
        _hata = r.mesaj;
        _bilgi = null;
      });
      return;
    }
    final emirler = r.data['emirler'];
    final iptal = (emirler is Map && emirler['iptal_edilen'] is List)
        ? (emirler['iptal_edilen'] as List).length
        : 0;
    final basarisiz = (emirler is Map && emirler['iptal_edilemeyen'] is List)
        ? (emirler['iptal_edilemeyen'] as List).length
        : 0;
    setState(() {
      _hata = null;
      _bilgi = 'KILL_SWITCH yazıldı. İptal edilen emir: $iptal · '
          'İptal edilemeyen: $basarisiz. Yeni emir açılmaz.';
    });
  }

  Widget _durumKarti() {
    final bekleyen = _items.where((p) => '${p['status']}' == 'bekliyor').length;
    // Bilinmeyen/eksik yanıt fail-closed: kağıt kabul edilir.
    final kagit = _gate['paper_only'] != false;
    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
      child: Padding(
        padding: const EdgeInsets.all(10),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Bekleyen: $bekleyen · Toplam: ${_items.length}',
                style: const TextStyle(fontWeight: FontWeight.bold)),
            Text('Mod: ${kagit ? 'Kağıt (gerçek emir kapalı)' : 'Gerçek emir açık'}'),
            Text('Kill switch: ${_kill ? 'AÇIK' : 'Kapalı'}',
                style: TextStyle(color: _kill ? Colors.red : null)),
          ],
        ),
      ),
    );
  }

  Widget _kart(Map<String, dynamic> p) {
    final id = '${p['id'] ?? ''}';
    final durum = '${p['status'] ?? ''}';
    final bekliyor = durum == 'bekliyor';
    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
      child: Padding(
        padding: const EdgeInsets.all(10),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('${p['symbol'] ?? ''} · ${p['side'] ?? ''} · '
                '${p['qty'] ?? ''} adet @ ${p['price'] ?? ''}'),
            Text('Durum: ${_durumMetni(durum)}'),
            if ('${p['reason'] ?? ''}'.isNotEmpty)
              Text('Gerekçe: ${p['reason']}'),
            if (bekliyor)
              Row(children: [
                FilledButton(
                    onPressed: _mesgul ? null : () => _onayla(id),
                    child: const Text('Onayla')),
                const SizedBox(width: 8),
                OutlinedButton(
                    onPressed: _mesgul ? null : () => _reddet(id),
                    child: const Text('Reddet')),
              ]),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Mobil Onay ve Durdurma')),
      body: ListView(
        children: [
          Padding(
            padding: const EdgeInsets.all(12),
            child: FilledButton.icon(
              style: FilledButton.styleFrom(backgroundColor: Colors.red),
              onPressed: _acilDurdur,
              icon: const Icon(Icons.stop_circle),
              label: const Text('ACİL DURDUR'),
            ),
          ),
          if (_hata != null)
            Card(
              color: Colors.red.shade50,
              margin: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
              child: Padding(
                padding: const EdgeInsets.all(10),
                child: Text('HATA: $_hata',
                    style: const TextStyle(color: Colors.red)),
              ),
            ),
          if (_bilgi != null)
            Card(
              color: Colors.green.shade50,
              margin: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
              child: Padding(
                padding: const EdgeInsets.all(10),
                child: Text(_bilgi!),
              ),
            ),
          if (!_yukleniyor && _hata == null) _durumKarti(),
          if (_yukleniyor)
            const Padding(
              padding: EdgeInsets.all(16),
              child: Center(child: CircularProgressIndicator()),
            )
          else if (_hata == null && _items.isEmpty)
            const Padding(
              padding: EdgeInsets.all(16),
              child: Text('Bekleyen emir yok.'),
            ),
          ..._items.map(_kart),
        ],
      ),
    );
  }
}
