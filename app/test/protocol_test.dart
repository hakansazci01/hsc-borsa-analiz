// ORK-4 — Flutter protokol testleri. Canlı emir YOK.
import 'package:flutter_test/flutter_test.dart';
import 'package:hsc_borsa_analiz/core/protocol.dart';

void main() {
  test('ack done yalnizca etki sonrasi', () {
    final ok = buildAck(7, true, 'navigated');
    final bad = buildAck(7, false, 'sayfa_yok');
    expect(ok.done, true);
    expect(bad.done, false);
    expect(bad.liveAllowed, false);
  });

  test('sira atlama yok, duplicate dusurulur', () {
    final t = SequenceTracker();
    t.publish(const BroadcastMessage(1, 'navigate', '/ana_panel'));
    t.publish(const BroadcastMessage(2, 'status_request', 'NO-GO'));
    expect(t.catchUp('mobil').length, 2);
    expect(t.apply('mobil', 1, effectOk: false)['applied'], false);
    expect(t.apply('mobil', 2, effectOk: true)['ok'], false);
    expect(t.apply('mobil', 1, effectOk: true)['last_seen_seq'], 1);
    expect(t.apply('mobil', 1, effectOk: true)['duplicate'], true);
    expect(t.apply('mobil', 2, effectOk: true)['last_seen_seq'], 2);
    expect(t.catchUp('mobil'), isEmpty);
  });

  test('N/A ve tazelik/baglanti rozeti', () {
    expect(formatValue(null), 'N/A');
    expect(formatValue('x'), 'N/A');
    expect(formatValue(0), '0.00');
    expect(freshnessLabel(null), 'N/A · veri yok');
    expect(freshnessLabel(DateTime.now().subtract(const Duration(minutes: 2))),
        contains('TAZE'));
    expect(connectionBadge(connected: false), contains('KOPTU'));
    expect(connectionBadge(connected: true), 'BAĞLI');
  });

  test('fromJson kontrat', () {
    final ev = BroadcastMessage.fromJson({
      'seq': 3,
      'payload': {'action': 'focus_page', 'target': 'cihaz_aynasi'},
      'live_allowed': false,
    });
    expect(ev.seq, 3);
    expect(ev.action, 'focus_page');
    expect(ev.liveAllowed, false);
  });
}
