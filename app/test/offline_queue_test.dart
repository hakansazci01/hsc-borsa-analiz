// Meta ::DEV4 — offline kuyruk: kopukken kayıp yok, bağlanınca sıralı gönderim.
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/offline_queue.dart';

void main() {
  test('kopukken komut kuyruğa girer, bağlanınca tek sefer gönderilir',
      () async {
    final storage = MemoryQueueStorage();
    final q = OfflineQueue(storage);
    await q.enqueue({'action': 'navigate', 'target': '/ana_panel'});
    await q.enqueue({'action': 'status_request', 'target': 'NO-GO'});
    expect(q.pendingCount, 2);

    // Yeni birqueue örneği aynı depodan okur (kalıcılık kanıtı).
    final restored = OfflineQueue(storage);
    final sent = <String>[];
    final n = await restored.drain((item) async {
      sent.add(item['action'] as String);
      return true;
    });
    expect(n, 2);
    expect(sent, ['navigate', 'status_request']);
    expect(restored.pendingCount, 0);
  });

  test('bayat komut (TTL asimi) drain edilmez, atılır (Meta ::DEV9)', () async {
    final q = OfflineQueue(MemoryQueueStorage(), ttlSeconds: 5);
    final old = DateTime.now().microsecondsSinceEpoch - 6000000; // 6 sn
    await q.enqueue({'action': 'navigate', 'queued_epoch': old});
    await q.enqueue({'action': 'status_request'});
    final sent = <String>[];
    final n = await q.drain((item) async {
      sent.add(item['action'] as String);
      return true;
    });
    expect(n, 1);
    expect(sent, ['status_request']);
    expect(q.expiredCount, 1);
    expect(q.pendingCount, 0);
  });

  test('başarısız gönderim kuyrukta kalır (kayıp yok)', () async {
    final q = OfflineQueue(MemoryQueueStorage());
    await q.enqueue({'action': 'focus_page'});
    final n = await q.drain((_) async => false);
    expect(n, 0);
    expect(q.pendingCount, 1);
  });
}
