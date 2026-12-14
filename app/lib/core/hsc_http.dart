// Merkezi HTTP kimlik katmanı: uzak sunucu token'ı HER isteğe eklenir.
//
// Neden HttpOverrides? Uygulamada onlarca dosya kendi HttpClient()'ını
// oluşturuyor. Tek tek değiştirmek yerine, tüm istemcileri burada sarıyoruz;
// token yoksa davranış öncekiyle aynıdır (yerel ağ modu bozulmaz).
import 'dart:io';

import 'hsc_token.dart';

class HscHttpOverrides extends HttpOverrides {
  @override
  HttpClient createHttpClient(SecurityContext? context) =>
      _TokenHttpClient(super.createHttpClient(context));
}

class _TokenHttpClient implements HttpClient {
  _TokenHttpClient(this._d);

  final HttpClient _d;

  HttpClientRequest _ekle(HttpClientRequest r) {
    final t = HscToken.value;
    // Başlık zaten varsa (ör. WS el sıkışması kendi eklediyse) TEKRAR EKLEME:
    // aksi halde sunucu 'token, token' birleşik değerini görür.
    final zaten = r.headers.value('X-HSC-Token') != null;
    if (!zaten && t != null && t.isNotEmpty) {
      r.headers.set('X-HSC-Token', t);
    }
    return r;
  }

  // ---- istekler: URL tabanlı olanlara token eklenir ----
  @override
  Future<HttpClientRequest> openUrl(String method, Uri url) async =>
      _ekle(await _d.openUrl(method, url));

  @override
  Future<HttpClientRequest> getUrl(Uri url) async => _ekle(await _d.getUrl(url));

  @override
  Future<HttpClientRequest> postUrl(Uri url) async =>
      _ekle(await _d.postUrl(url));

  @override
  Future<HttpClientRequest> putUrl(Uri url) async => _ekle(await _d.putUrl(url));

  @override
  Future<HttpClientRequest> deleteUrl(Uri url) async =>
      _ekle(await _d.deleteUrl(url));

  @override
  Future<HttpClientRequest> patchUrl(Uri url) async =>
      _ekle(await _d.patchUrl(url));

  @override
  Future<HttpClientRequest> headUrl(Uri url) async =>
      _ekle(await _d.headUrl(url));

  @override
  Future<HttpClientRequest> open(
          String method, String host, int port, String path) =>
      _d.open(method, host, port, path);

  @override
  Future<HttpClientRequest> get(String host, int port, String path) =>
      _d.get(host, port, path);

  @override
  Future<HttpClientRequest> post(String host, int port, String path) =>
      _d.post(host, port, path);

  @override
  Future<HttpClientRequest> put(String host, int port, String path) =>
      _d.put(host, port, path);

  @override
  Future<HttpClientRequest> delete(String host, int port, String path) =>
      _d.delete(host, port, path);

  @override
  Future<HttpClientRequest> patch(String host, int port, String path) =>
      _d.patch(host, port, path);

  @override
  Future<HttpClientRequest> head(String host, int port, String path) =>
      _d.head(host, port, path);

  // ---- ayarlar: doğrudan iletilir ----
  @override
  bool get autoUncompress => _d.autoUncompress;
  @override
  set autoUncompress(bool v) => _d.autoUncompress = v;
  @override
  Duration? get connectionTimeout => _d.connectionTimeout;
  @override
  set connectionTimeout(Duration? v) => _d.connectionTimeout = v;
  @override
  int? get maxConnectionsPerHost => _d.maxConnectionsPerHost;
  @override
  set maxConnectionsPerHost(int? v) => _d.maxConnectionsPerHost = v;
  @override
  Duration get idleTimeout => _d.idleTimeout;
  @override
  set idleTimeout(Duration v) => _d.idleTimeout = v;
  @override
  String? get userAgent => _d.userAgent;
  @override
  set userAgent(String? v) => _d.userAgent = v;
  @override
  set authenticate(
          Future<bool> Function(Uri url, String scheme, String? realm)? f) =>
      _d.authenticate = f;
  @override
  set authenticateProxy(
          Future<bool> Function(
                  String host, int port, String scheme, String? realm)?
              f) =>
      _d.authenticateProxy = f;
  @override
  set findProxy(String Function(Uri url)? f) => _d.findProxy = f;
  @override
  set badCertificateCallback(
          bool Function(X509Certificate cert, String host, int port)? cb) =>
      _d.badCertificateCallback = cb;
  @override
  set keyLog(void Function(String line)? f) => _d.keyLog = f;
  @override
  set connectionFactory(
          Future<ConnectionTask<Socket>> Function(
                  Uri url, String? proxyHost, int? proxyPort)?
              f) =>
      _d.connectionFactory = f;

  @override
  void close({bool force = false}) => _d.close(force: force);
  @override
  void addCredentials(
          Uri url, String realm, HttpClientCredentials credentials) =>
      _d.addCredentials(url, realm, credentials);
  @override
  void addProxyCredentials(String host, int port, String realm,
          HttpClientCredentials credentials) =>
      _d.addProxyCredentials(host, port, realm, credentials);
}
