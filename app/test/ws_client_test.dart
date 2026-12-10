// Meta ::UX2 — gerçek kopma davranışı testi (taklit kanal, ağ YOK).
import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/protocol.dart';
import 'package:hsc_borsa_analiz/core/ws_client.dart';

class FakeSink {
  final List<dynamic> sent = [];
  void add(dynamic value) => sent.add(value);
  void close() {}
}

class FakeChannel {
  final StreamController<dynamic> controller = StreamController.broadcast();
  final FakeSink sink = FakeSink();
  Stream<dynamic> get stream => controller.stream;
  void close() => controller.close();
  void drop() => controller.addError('baglanti_koptu');
}

void main() {
  test('kopma < 3sn icinde KOPTU ve salt okunur, sonra reconnect', () async {
    final fakes = <FakeChannel>[];
    final client = WsClient(
      'ws://test/ws/seq',
      device: 'mobil',
      factory: (_) {
        final f = FakeChannel();
        fakes.add(f);
        return f;
      },
    );

    client.connect();
    expect(client.connected, true);
    client.send({'type': 'command', 'action': 'status_request'});
    expect(fakes.first.sink.sent.length, 1);

    // Gerçek kopma simülasyonu: kanal hata veriyor.
    fakes.first.drop();
    await Future.delayed(const Duration(milliseconds: 50));
    expect(client.connected, false);
    expect(client.reconnecting, true);
    expect(client.healthState, 'YENIDEN_DENENIYOR'); // ::DEV20
    expect(client.nextRetryMs, greaterThanOrEqualTo(100));
    expect(
        connectionBadge(
            connected: client.connected, reconnecting: client.reconnecting),
        contains('KOPTU'));

    // Kopukken komut gönderilmez (fail-closed).
    client.send({'type': 'command', 'action': 'place_order'});
    expect(fakes.first.sink.sent.length, 1);

    // Backoff sonrası yeniden bağlanır.
    await Future.delayed(const Duration(milliseconds: 200));
    expect(fakes.length, 2);
    expect(client.connected, true);
    client.close();
  });
}
