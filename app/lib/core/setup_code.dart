// Telefon kurulum kodu çözücü (Meta ::DEV35) — kamera izni YOK.
import 'dart:convert';

const String kSetupPrefix = 'HSC1-';

class SetupCode {
  static String checksum(String payload) {
    final bytes = payload.codeUnits;
    var total = 0;
    for (var i = 0; i < bytes.length; i++) {
      total += (i + 1) * bytes[i];
    }
    return (total % 65536).toRadixString(16).toUpperCase().padLeft(4, '0');
  }

  /// Panodaki metin geçerli HSC1 koduysa host:port döner; değilse null.
  /// (Adres ekranı açılırken otomatik doldurma için.)
  static String? hostFromClipboard(String? text) {
    final s = (text ?? '').trim();
    if (s.isEmpty) return null;
    return decode(s);
  }

  /// Koddan host:port çıkarır. Hatalı/eksik kod fail-closed döner.
  static String? decode(String code) {
    final s = code.trim();
    if (!s.toUpperCase().startsWith(kSetupPrefix)) return null;
    final body = s.substring(kSetupPrefix.length);
    final idx = body.lastIndexOf('-');
    if (idx <= 0) return null;
    final payload = body.substring(0, idx);
    final chk = body.substring(idx + 1);
    if (checksum(payload).toUpperCase() != chk.toUpperCase()) return null;
    try {
      final padded = payload + '=' * ((4 - payload.length % 4) % 4);
      final raw = utf8.decode(base64Url.decode(padded));
      final cut = raw.lastIndexOf(':');
      if (cut <= 0) return null;
      final host = raw.substring(0, cut);
      final port = int.parse(raw.substring(cut + 1));
      if (host.isEmpty ||
          host.contains(RegExp(r'\s')) ||
          host.contains('://') ||
          port <= 0 ||
          port > 65535) {
        return null;
      }
      return '$host:$port';
    } catch (_) {
      return null;
    }
  }
}
