// Meta ::DEV12 + Gemini — Flutter tarafında kopma→kuyruk→TTL→replay zinciri.
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/offline_queue.dart';

void main() {
  test('kopma → offline kuyruk → TTL → replay guard → yakınsama', () async {
    final q = OfflineQueue(MemoryQueueStorage(), ttlSeconds: 60);
    final old = DateTime.now().microsecondsSinceEpoch - 120000000; // 120 sn

    // Cihaz kopukken üç komut gelir; biri bayat.
    await q.enqueue(
        {'action': 'navigate', 'client_order_id': 'A', 'queued_epoch': old});
    await q.enqueue({'action': 'status_request', 'client_order_id': 'B'});
    await q.enqueue({'action': 'focus_page', 'client_order_id': 'C'});
    expect(q.pendingCount, 3);

    // Bağlantı gelir: bayat atılır, taze olanlar sırayla gönderilir,
    // aynı id ikinci kez gelirse replay guard reddeder.
    final sent = <String>[];
    final seen = <String>{};
    final n = await q.drain((item) async {
      final id = item['client_order_id'] as String;
      if (!seen.add(id)) return false;
      sent.add(id);
      return true;
    });

    expect(n, 2);
    expect(sent, ['B', 'C']);
    expect(q.expiredCount, 1);
    expect(q.pendingCount, 0);
  });
}
