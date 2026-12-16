// WebSocket istemcisi — tek bağlantı, çift yönlü, exponential backoff.
// Kopma: salt okunur; bağlanınca last_seen_seq+1'den catch-up.
import 'dart:async';
import 'dart:convert';
import 'dart:math';
import 'package:web_socket_channel/web_socket_channel.dart';
import 'offline_queue.dart';
import 'protocol.dart';

typedef ChannelFactory = dynamic Function(Uri url);

class WsClient {
  final String url;
  final String device;
  final ChannelFactory channelFactory;
  final OfflineQueue queue;
  final Random _random;
  /// Bağlantı anında oturum token'ını verir (giriş öncesi boş olabilir).
  final String Function()? tokenProvider;
  static const int maxAttempts = 8;
  int? nextRetryMs;
  Timer? _retryTimer;
  dynamic _channel; // dynamic: testlerde taklit kanal enjekte edilebilsin
  StreamSubscription? _sub;
  final SequenceTracker tracker = SequenceTracker();
  int _attempt = 0;
  bool _closedByUser = false;
  DateTime? lastMessageAt;
  int? lastAckSeq;
  DateTime? lastAckAt;
  double? lastLatencyMs;
  final List<DateTime> _sendTimes = [];

  double? get p95LatencyMs {
    if (_latencies.isEmpty) return null;
    final data = List<double>.from(_latencies)..sort();
    return data[((data.length - 1) * 0.95).round()];
  }

  final List<double> _latencies = [];

  bool get reconnecting => !_closedByUser && !connected;
  int get attempt => _attempt;

  /// Meta ::DEV20 — kullanıcıya net durum: BAGLI / YENIDEN_DENENIYOR / KOPTU.
  String get healthState => _closedByUser
      ? 'KAPALI'
      : (connected
          ? 'BAGLI'
          : (_attempt >= maxAttempts ? 'KOPTU' : 'YENIDEN_DENENIYOR'));

  final StreamController<dynamic> messages = StreamController.broadcast();

  WsClient(this.url,
      {this.device = 'mobil',
      ChannelFactory? factory,
      OfflineQueue? queue,
      Random? random,
      this.tokenProvider})
      : channelFactory = factory ?? ((uri) => WebSocketChannel.connect(uri)),
        queue = queue ?? OfflineQueue(MemoryQueueStorage()),
        _random = random ?? Random();

  bool get connected => _channel != null && !_closedByUser;

  void connect() {
    _closedByUser = false;
    // Eski bağlantıyı kapat: geri çağrıları yeni bağlantıyı ezmesin
    // (yoksa her yeniden bağlanma bir öncekini öldürür → bağlantı fırtınası).
    _sub?.cancel();
    _sub = null;
    try {
      _channel?.sink.close();
    } catch (_) {}
    final token = tokenProvider?.call() ?? '';
    final sorgu = 'device=$device${token.isNotEmpty ? '&token=$token' : ''}';
    final ch = channelFactory(Uri.parse('$url?$sorgu'));
    _channel = ch;
    // Yeniden bağlanınca bekleyen komutları sırayla gönder (Meta ::DEV4).
    unawaited(queue.drain((item) async {
      if (!connected) return false;
      _channel!.sink.add(jsonEncode(item));
      return true;
    }));
    _sub = ch.stream.listen(
      (data) {
        lastMessageAt = DateTime.now();
        // Sunucu JSON METNI gonderir; Map bekleyen kontroller icin coz.
        dynamic veri = data;
        if (data is String) {
          try {
            veri = jsonDecode(data);
          } catch (_) {}
        }
        // Bağlantı gerçekten çalışıyor → kurtarma durumunu sıfırla.
        if (_attempt != 0 || nextRetryMs != null) {
          _attempt = 0;
          nextRetryMs = null;
        }
        if (veri is Map<String, dynamic> && veri['type'] == 'ack') {
          lastAckSeq = (veri['seq'] as num?)?.toInt();
          lastAckAt = DateTime.now();
          if (_sendTimes.isNotEmpty) {
            final sentAt = _sendTimes.removeAt(0);
            lastLatencyMs =
                lastAckAt!.difference(sentAt).inMilliseconds.toDouble();
            _latencies.add(lastLatencyMs!);
            if (_latencies.length > 1000) _latencies.removeAt(0);
          }
        }
        messages.add(veri);
        if (veri is Map<String, dynamic> && veri['type'] == 'broadcast') {
          tracker.publish(BroadcastMessage.fromJson(veri));
        }
      },
      onError: (_) {
        if (identical(_channel, ch)) _reconnect();
      },
      onDone: () {
        if (identical(_channel, ch)) _reconnect();
      },
    );
  }

  Future<void> send(Map<String, dynamic> payload) async {
    _sendTimes.add(DateTime.now());
    if (!connected) {
      await queue.enqueue(payload); // kopuksa KAYDET, kaybolmasın
      return;
    }
    // WebSocket soketi yalnizca metin/ikili kabul eder: JSON'a cevir.
    _channel!.sink.add(jsonEncode(payload));
  }

  void _reconnect() {
    _sub?.cancel();
    _sub = null;
    _channel = null;
    if (_closedByUser) return;
    _attempt++;
    if (_attempt > maxAttempts) {
      nextRetryMs =
          null; // KOPTU: otomatik denemeyi bırak, kullanıcı karar verir
      return;
    }
    // Exponential backoff + jitter (thundering herd önleme) —Meta ::DEV20.
    final exp = 100 * pow(2, (_attempt - 1).clamp(0, 8)).toInt();
    final base = exp.clamp(100, 30000);
    final jitter = _random.nextInt((base * 0.25).toInt() + 1);
    nextRetryMs = base + jitter;
    _retryTimer?.cancel();
    _retryTimer = Timer(Duration(milliseconds: nextRetryMs!), () {
      if (!_closedByUser) connect();
    });
  }

  /// Kullanıcı "Yeniden dene" bastığında sayacı sıfırlayıp bağlanır.
  void retryNow() {
    _attempt = 0;
    nextRetryMs = null;
    connect();
  }

  void close() {
    _closedByUser = true;
    _retryTimer?.cancel();
    _retryTimer = null;
    _sub?.cancel();
    _channel?.sink.close();
    _channel = null;
  }
}
