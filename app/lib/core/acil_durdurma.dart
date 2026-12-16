// 8b/P0-66 — Acil durdurma düğmesi: İKİ ADIMLI onay + Türkçe sonuç ekranı.
import 'package:flutter/material.dart';

import 'mobil_onay.dart';

/// Sonuç metni (Türkçe). Widget testinde doğrudan sınanır.
String acilDurdurmaSonucu(MobilOnaySonuc r) {
  if (!r.ok) {
    return 'Acil durdurma BAŞARISIZ: ${r.mesaj}';
  }
  final emirler = r.data['emirler'];
  final iptal = (emirler is Map && emirler['iptal_edilen'] is List)
      ? (emirler['iptal_edilen'] as List).length
      : 0;
  final basarisiz = (emirler is Map && emirler['iptal_edilemeyen'] is List)
      ? (emirler['iptal_edilemeyen'] as List).length
      : 0;
  final kill = r.data['kill_switch'] == true;
  return '${kill ? 'KILL_SWITCH yazıldı.' : 'KILL_SWITCH doğrulanamadı!'} '
      'İptal edilen emir: $iptal · İptal edilemeyen: $basarisiz. '
      'Yeni emir açılmaz.';
}

class AcilDurdurmaButonu extends StatefulWidget {
  final MobilOnayClient client;
  final VoidCallback? onTamam;
  final bool genis;

  const AcilDurdurmaButonu(
      {super.key, required this.client, this.onTamam, this.genis = true});

  @override
  State<AcilDurdurmaButonu> createState() => _AcilDurdurmaButonuState();
}

class _AcilDurdurmaButonuState extends State<AcilDurdurmaButonu> {
  bool _mesgul = false;

  Future<void> _baslat() async {
    if (_mesgul) return;
    final devam = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Acil durdurma'),
        content: const Text(
            'KILL_SWITCH yazılacak ve açık emirler iptal edilmeye çalışılacak. '
            'Devam edilsin mi?'),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(ctx, false),
              child: const Text('Vazgeç')),
          FilledButton(
              onPressed: () => Navigator.pop(ctx, true),
              child: const Text('Devam')),
        ],
      ),
    );
    if (devam != true || !mounted) return;
    final onay = await showDialog<bool>(
      context: context,
      builder: (ctx) {
        final controller = TextEditingController();
        return StatefulBuilder(
            builder: (ctx, setS) => AlertDialog(
                  title: const Text('Son onay'),
                  content: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text('Onaylamak için DURDUR yazın.'),
                      TextField(
                        controller: controller,
                        onChanged: (_) => setS(() {}),
                        decoration:
                            const InputDecoration(hintText: 'DURDUR'),
                      ),
                    ],
                  ),
                  actions: [
                    TextButton(
                        onPressed: () => Navigator.pop(ctx, false),
                        child: const Text('Vazgeç')),
                    FilledButton(
                        onPressed:
                            controller.text.trim().toUpperCase() == 'DURDUR'
                                ? () => Navigator.pop(ctx, true)
                                : null,
                        child: const Text('Durdur')),
                  ],
                ));
      },
    );
    if (onay != true || !mounted) return;
    setState(() => _mesgul = true);
    final r = await widget.client.killSwitch();
    if (mounted) setState(() => _mesgul = false);
    widget.onTamam?.call();
    if (!mounted) return;
    await showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(r.ok ? 'Acil durdurma tamam' : 'Acil durdurma başarısız'),
        content: Text(acilDurdurmaSonucu(r)),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(ctx),
              child: const Text('Kapat')),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) => SizedBox(
        width: widget.genis ? double.infinity : null,
        child: FilledButton.icon(
          style: FilledButton.styleFrom(
              backgroundColor: Colors.red,
              minimumSize: const Size(64, 48)),
          onPressed: _mesgul ? null : _baslat,
          icon: const Icon(Icons.stop_circle),
          label: Text(_mesgul ? 'Durduruluyor…' : 'ACİL DURDUR'),
        ),
      );
}
