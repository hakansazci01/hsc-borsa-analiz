// Anayasa v1.0 Bölüm 6 — WebSocket mesaj sözleşmesi (Dart tarafı).
// done yalnızca etki başarılıysa; last_seen_seq apply sonrası ilerler.
// ignore_for_file: library_private_types_in_public_api
import 'l10n_runtime.dart';

class BroadcastMessage {
  final int seq;
  final String action;
  final String target;
  final bool liveAllowed;

  const BroadcastMessage(this.seq, this.action, this.target,
      {this.liveAllowed = false});

  factory BroadcastMessage.fromJson(Map<String, dynamic> j) => BroadcastMessage(
        (j['seq'] as num?)?.toInt() ?? 0,
        (j['payload']?['action'] as String?) ?? '',
        (j['payload']?['target'] as String?) ?? '',
        liveAllowed: j['live_allowed'] == true,
      );
}

class AckMessage {
  final int seq;
  final String status;
  final String effect;
  final bool liveAllowed;

  const AckMessage(this.seq, this.status, this.effect,
      {this.liveAllowed = false});

  factory AckMessage.fromJson(Map<String, dynamic> j) => AckMessage(
        (j['seq'] as num?)?.toInt() ?? 0,
        (j['status'] as String?) ?? 'pending',
        (j['effect'] as String?) ?? '',
        liveAllowed: j['live_allowed'] == true,
      );

  bool get done => status == 'done';
}

AckMessage buildAck(int seq, bool effectOk, String effect) => AckMessage(
      seq,
      effectOk ? 'done' : 'pending',
      effect,
      liveAllowed: false,
    );

String formatValue(dynamic value) {
  if (value == null) return 'N/A';
  final v = double.tryParse(value.toString());
  if (v == null || v.isNaN || v.isInfinite) return 'N/A';
  return v.toStringAsFixed(2);
}

String freshnessLabel(DateTime? last, {int expectedMin = 15}) {
  if (last == null) return L.tr('N/A · veri yok');
  final age = DateTime.now().difference(last).inMinutes;
  if (age <= expectedMin) return '${L.tr('TAZE')} · $age ${L.tr('dk önce')}';
  if (age <= (expectedMin * 1.5).round()) return '${L.tr('GECİKMELİ')} · $age ${L.tr('dk')}';
  return '${L.tr('BAYAT')} · $age ${L.tr('dk')} — ${L.tr('karar verilmez')}';
}

String connectionBadge({required bool connected, bool reconnecting = false}) {
  if (!connected || reconnecting) return L.tr('KOPTU — salt okunur');
  return L.tr('BAĞLI');
}

class SequenceTracker {
  final Map<String, int> _applied = {};
  final List<BroadcastMessage> _events = [];

  void publish(BroadcastMessage event) => _events.add(event);

  List<BroadcastMessage> catchUp(String device) => _events
      .where((e) => e.seq > (_applied[device] ?? 0))
      .toList(growable: false);

  Map<String, dynamic> apply(String device, int seq, {required bool effectOk}) {
    final seen = _applied[device] ?? 0;
    if (seq <= seen) {
      return {'ok': true, 'duplicate': true, 'last_seen_seq': seen};
    }
    if (seq != seen + 1) {
      return {'ok': false, 'reason': 'sira_atlanmasin', 'last_seen_seq': seen};
    }
    if (!effectOk) {
      return {
        'ok': true,
        'applied': false,
        'last_seen_seq': seen,
        'reason': 'etki_basarisiz_seq_ilerlemez'
      };
    }
    _applied[device] = seq;
    return {'ok': true, 'applied': true, 'last_seen_seq': seq};
  }

  int lastSeen(String device) => _applied[device] ?? 0;
}
