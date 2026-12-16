// P0-66 — Mobil emir onayı ve acil durdurma ekranı (Türkçe, fail-closed).
import 'package:flutter/material.dart';

import 'acil_durdurma.dart';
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
  int _limit = 0;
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
        final lim = r.data['limit_takip'];
        _limit = lim is List ? lim.length : 0;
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
            Text('Limit takip: $_limit'),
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
              // 8e: dar ekranda taşmasın (Row yerine Wrap).
              Wrap(spacing: 8, runSpacing: 4, children: [
                FilledButton(
                    style: FilledButton.styleFrom(
                        minimumSize: const Size(64, 48)),
                    onPressed: _mesgul ? null : () => _onayla(id),
                    child: const Text('Onayla')),
                OutlinedButton(
                    style: OutlinedButton.styleFrom(
                        minimumSize: const Size(64, 48)),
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
          // 8f: panik/kill durumunda kırmızı uyarı bandı.
          if (_kill)
            Container(
              key: const Key('kill_bandi'),
              width: double.infinity,
              margin: const EdgeInsets.fromLTRB(12, 8, 12, 0),
              padding: const EdgeInsets.all(10),
              color: Colors.red.shade700,
              child: const Text(
                'KILL_SWITCH AKTİF — yeni emir açılmaz. Kaldırmak insan onayı ister.',
                style: TextStyle(color: Colors.white, fontWeight: FontWeight.bold),
              ),
            ),
          Padding(
            padding: const EdgeInsets.all(12),
            child: AcilDurdurmaButonu(
                client: _client, onTamam: () => _yukle()),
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
