// İlk açılış sihirbazı durumu (Meta ::DEV34) — tek bayrak, dart:io dosyası.
import 'dart:io';

class Onboarding {
  static File get _file {
    final base = Platform.environment['HSC_DATA_DIR'] ?? Directory.current.path;
    return File('$base${Platform.pathSeparator}hsc_onboarding_done');
  }

  static Future<bool> needs() async {
    try {
      return !_file.existsSync();
    } catch (_) {
      return false; // fail-closed: belirsizse sihirbazı zorlama
    }
  }

  static Future<void> complete() async {
    await _file.writeAsString('done');
  }

  static Future<void> reset() async {
    try {
      if (_file.existsSync()) await _file.delete();
    } catch (_) {
      // yoksa zaten sıfır
    }
  }
}
