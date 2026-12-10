// Offline kuyruğun kalıcı (yerel) deposu — native plugin YOK (symlink sorunu).
// dart:io File: Windows ve Android'de yazılabilir uygulama dizini.
import 'dart:convert';
import 'dart:io';

import 'data_dir.dart';

import 'offline_queue.dart';

class FileQueueStorage implements QueueStorage {
  final String fileName;

  FileQueueStorage({this.fileName = 'hsc_offline_queue.json'});

  File get _file => appDataFile(fileName);

  @override
  Future<List<Map<String, dynamic>>> load() async {
    try {
      final f = _file;
      if (!f.existsSync()) return [];
      final decoded = jsonDecode(await f.readAsString());
      if (decoded is! List) return [];
      return decoded
          .whereType<Map>()
          .map((m) => Map<String, dynamic>.from(m))
          .toList();
    } catch (_) {
      return []; // bozuk kayıt: fail-closed
    }
  }

  @override
  Future<void> save(List<Map<String, dynamic>> items) async {
    await _file.writeAsString(jsonEncode(items));
  }
}
