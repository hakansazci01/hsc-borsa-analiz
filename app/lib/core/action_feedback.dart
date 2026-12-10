// İşlem geri bildirimi (Meta + Gemini ::DEV80) — Windows ile AYNI sözleşme.
// Her işlem: ne yaptım / nasıl / beklenen / sonuç / sıradaki adım.
// Salt okunur, gerçek emir YOK, NO-GO.
import 'package:flutter/material.dart';

class ActionSpec {
  final String title;
  final String what;
  final String how;
  final String expected;
  final String next;

  const ActionSpec(
      {required this.title,
      required this.what,
      required this.how,
      required this.expected,
      required this.next});
}

const Map<String, ActionSpec> kActionSpecs = <String, ActionSpec>{
  'install.link': ActionSpec(
      title: 'Kurulum bağlantısı hazır',
      what: 'Telefonunuza kurulum bağlantısı ve SMS metni hazırlandı.',
      how:
          'Bilgisayar kendi adresini buldu; bağlantı tek kullanımlık ve 10 dakika geçerli.',
      expected:
          'SMS\'i gönderip bağlantıyı telefonda açın, "APK\'yı indir" düğmesine basın, sonra yükleyin.',
      next:
          "Telefonda \"Bilinmeyen kaynaklardan yükleme\" onayını siz verirsiniz."),
  'install.copy': ActionSpec(
      title: 'Bağlantı kopyalandı',
      what: 'Kurulum bağlantısı bilgisayarınızın panosuna kopyalandı.',
      how: 'Yerel pano kullanıldı; internete veya bir servise gönderilmedi.',
      expected: 'Bağlantıyı bir mesaja yapıştırıp telefonda açmanız.',
      next: 'Bağlantı 10 dakika sonra kendiliğinden geçersiz olur.'),
  'install.sms': ActionSpec(
      title: 'SMS uygulaması açıldı',
      what: 'Telefon numaranızla SMS uygulamasına geçildi.',
      how: 'Mesaj metni hazır geldi; hiçbir API anahtarı kullanılmadı.',
      expected: 'GÖNDER düğmesine sizin basmanız.',
      next: 'SMS\'i gönderdikten sonra bağlantıyı telefondan açın.'),
  'install.reset': ActionSpec(
      title: 'Yeni bağlantı hazırlanabilir',
      what: 'Önceki bağlantı ekrandan kaldırıldı.',
      how: 'Eski tek kullanımlık kod silinmedi; sadece ekran sıfırlandı.',
      expected: 'Yeni bir bağlantı oluşturmanız.',
      next: 'İsterseniz "Yeni bağlantı oluştur" ile tekrar deneyin.'),
  'analysis.scan': ActionSpec(
      title: 'Tarama tamamlandı',
      what: 'Seçili hisseler için sinyal ve risk verileri okundu.',
      how:
          'Gerçek piyasa verisi kullanıldı; sonuçlar maliyet sonrası NET hesaplandı.',
      expected: 'Sinyal kartlarını inceleyip kararı sizin vermeniz.',
      next: 'Kanıt doğrulanmadan sistem GO vermez; gerçek emir gönderilmez.'),
  'exchange.refresh': ActionSpec(
      title: 'Dünya borsaları güncellendi',
      what: 'Bölge → borsa → sembol listesi yenilendi.',
      how: 'Ücretsiz veri kaynağı kullanıldı; API anahtarı istenmedi.',
      expected: 'Listeyi incelemeniz; fiyatlar gecikmeli olabilir.',
      next: 'Veri yoksa panel "VERİ-YOK" der; asla tahmin üretmez.'),
  'portfolio.refresh': ActionSpec(
      title: 'Kurgusal portföy yenilendi',
      what: 'Paper portföyünüzdeki kurgusal işlemler güncellendi.',
      how: 'Yalnızca kayıtlı kurgusal veri okundu; bakiye değişmedi.',
      expected: 'NET sonucu ve HODL karşılaştırmasını görmeniz.',
      next: 'Maliyet sonrası NET kanıtı yoksa NO-GO korunur.'),
  'evidence.save': ActionSpec(
      title: 'Kanıt kaydedildi',
      what: 'Deney kanıtı denetim defterine eklendi.',
      how: 'Kayıt salt okunur deftere yazıldı; değiştirilemez.',
      expected: 'Kanıtın doğrulanmasını beklemeniz.',
      next: 'Doğrulanmadan GO verilmez; gerçek emir çıkmaz.'),
  'paper.order': ActionSpec(
      title: 'Kurgusal işlem kaydedildi',
      what: 'İşlem yalnızca paper defterine yazıldı.',
      how: 'Gerçek borsaya hiçbir emir gönderilmedi.',
      expected: 'Maliyet sonrası NET sonucu görmeniz.',
      next: 'NO-GO korunur; karar yine sizde.'),
};

class ActionFeedback {
  final String action;
  final bool ok;
  final String title;
  final String what;
  final String how;
  final String expected;
  final String result;
  final String next;

  ActionFeedback(
      {required this.action,
      required this.ok,
      required this.title,
      required this.what,
      required this.how,
      required this.expected,
      required this.result,
      required this.next});
}

ActionFeedback actionCard(String id, {bool ok = true, String detail = ''}) {
  final spec = kActionSpecs[id.trim()];
  if (spec == null) {
    return ActionFeedback(
      action: id,
      ok: false,
      title: 'İşlem tanınmadı',
      what: 'Bu işlem için açıklama bulunamadı.',
      how: 'Hiçbir değişiklik yapılmadı.',
      expected: 'Bilinen bir işlem seçmeniz.',
      result: detail.trim().isEmpty ? 'İşlem tamamlanamadı.' : detail.trim(),
      next: 'NO-GO korunur; gerçek emir YOK.',
    );
  }
  return ActionFeedback(
    action: id,
    ok: ok,
    title: spec.title,
    what: spec.what,
    how: spec.how,
    expected: spec.expected,
    result: detail.trim().isEmpty
        ? (ok ? 'İşlem tamamlandı.' : 'İşlem tamamlanamadı.')
        : detail.trim(),
    next: spec.next,
  );
}

class ActionFeedbackCard extends StatelessWidget {
  final String action;
  final bool ok;
  final String detail;

  const ActionFeedbackCard(
      {super.key, required this.action, this.ok = true, this.detail = ''});

  @override
  Widget build(BuildContext context) {
    final c = actionCard(action, ok: ok, detail: detail);
    return Card(
      margin: const EdgeInsets.symmetric(vertical: 6),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Icon(ok ? Icons.check_circle : Icons.error,
                color: ok ? Colors.teal : Colors.red, size: 20),
            const SizedBox(width: 8),
            Expanded(
                child: Text(c.title,
                    style: const TextStyle(
                        fontWeight: FontWeight.bold, fontSize: 13))),
          ]),
          const SizedBox(height: 6),
          Text('Ne yaptım? ${c.what}', style: const TextStyle(fontSize: 12)),
          Text('Nasıl? ${c.how}', style: const TextStyle(fontSize: 12)),
          Text('Beklenen: ${c.expected}', style: const TextStyle(fontSize: 12)),
          Text('Sonuç: ${c.result}', style: const TextStyle(fontSize: 12)),
          const SizedBox(height: 4),
          const Text('Sıradaki adım · NO-GO · gerçek emir YOK',
              style: TextStyle(fontSize: 10, color: Colors.grey)),
          Text(c.next,
              style: const TextStyle(fontSize: 10, color: Colors.grey)),
        ]),
      ),
    );
  }
}
