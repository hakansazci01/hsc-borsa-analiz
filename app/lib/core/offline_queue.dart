// Meta ::DEV4 + Gemini ::DEV4 — offline komut kuyruğu + reconnect sync.
// Meta ::DEV9 + Gemini ::DEV9 — bayat komut TTL + replay guard.
// Kopukken komut KAYBOLMAZ; bağlanınca sırayla gönderilir (idempotent).
// BAYAT komut (TTL aşımı) tear-down'da ATILIR, oynatılmaz. Canlı emir YOK.
import 'dart:async';

/// Varsayılan komut yaşam süresi (saniye) —Meta ::DEV9.
const int kCommandTtlSeconds = 120;

abstract class QueueStorage {
  Future<List<Map<String, dynamic>>> load();
  Future<void> save(List<Map<String, dynamic>> items);
}

class MemoryQueueStorage implements QueueStorage {
  final List<Map<String, dynamic>> _items = [];

  @override
  Future<List<Map<String, dynamic>>> load() async =>
      List<Map<String, dynamic>>.from(_items);

  @override
  Future<void> save(List<Map<String, dynamic>> items) async {
    _items
      ..clear()
      ..addAll(items);
  }
}

class OfflineQueue {
  final QueueStorage storage;
  final List<Map<String, dynamic>> _items = [];
  bool _loaded = false;
  final int ttlSeconds;
  int expiredCount = 0;

  OfflineQueue(this.storage, {this.ttlSeconds = kCommandTtlSeconds});

  Future<void> _ensureLoaded() async {
    if (_loaded) return;
    _items.addAll(await storage.load());
    _loaded = true;
  }

  int get pendingCount => _items.length;

  Future<Map<String, dynamic>> enqueue(Map<String, dynamic> payload) async {
    await _ensureLoaded();
    final rec = Map<String, dynamic>.from(payload);
    rec['client_order_id'] ??= 'q-${DateTime.now().microsecondsSinceEpoch}';
    final now = DateTime.now();
    rec['queued_at'] ??= now.toIso8601String();
    rec['queued_epoch'] ??= now.microsecondsSinceEpoch; // güvenilir yaş hesabı
    _items.add(rec);
    await storage.save(_items);
    return rec;
  }

  /// Bağlantı gelince sırayla gönderir. Başarılı olan kuyruktan düşer.
  Future<int> drain(Future<bool> Function(Map<String, dynamic>) send) async {
    await _ensureLoaded();
    var sent = 0;
    final remaining = <Map<String, dynamic>>[];
    final nowUs = DateTime.now().microsecondsSinceEpoch;
    final ttlUs = ttlSeconds * 1000000;
    for (final item in _items) {
      final born = item['queued_epoch'];
      final ageUs = born is int ? nowUs - born : null;
      if (ageUs != null && ageUs > ttlUs) {
        expiredCount++; // bayat komut: ASLA oynatılmaz
        continue;
      }
      final ok = await send(item);
      if (ok) {
        sent++;
      } else {
        remaining.add(item);
      }
    }
    _items
      ..clear()
      ..addAll(remaining);
    await storage.save(_items);
    return sent;
  }

  Future<void> clear() async {
    _items.clear();
    await storage.save(_items);
  }
}
