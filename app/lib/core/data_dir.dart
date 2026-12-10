// Yazılabilir uygulama veri dizini (tek kaynak).
//
// Android'de `Directory.current` "/" (salt okunur) olduğu için eski kod
// dosyaları açamıyordu (ölçüldü: //hsc_host.json, //hsc_onboarding_done).
// Bu modül sırayla adayları dener ve GERÇEKTEN yazılabileni seçer.
import 'dart:io';

Directory? _cache;

Directory appDataDir() {
  if (_cache != null) return _cache!;
  final adaylar = <Directory>[
    if ((Platform.environment['HSC_DATA_DIR'] ?? '').isNotEmpty)
      Directory(Platform.environment['HSC_DATA_DIR']!),
    // Android'de KALICI uygulama dizini: cache'in kardeşi "files".
    // (cache yeniden kurulumda temizlenebilir; ayarlar kaybolmamalı.)
    if (Platform.isAndroid)
      Directory('${Directory.systemTemp.path}${Platform.pathSeparator}..'
          '${Platform.pathSeparator}files'),
    Directory.systemTemp,
    Directory.current,
  ];
  for (final d in adaylar) {
    try {
      d.createSync(recursive: true);
      final probe = File('${d.path}${Platform.pathSeparator}.hsc_yaz_testi');
      probe.writeAsStringSync('x');
      probe.deleteSync();
      return _cache = d;
    } catch (_) {
      continue;
    }
  }
  return _cache = Directory.systemTemp;
}

File appDataFile(String name) =>
    File('${appDataDir().path}${Platform.pathSeparator}$name');
