// P0-66 — mobil onay/durdurma ekranı widget testleri (ağa çıkmaz).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:hsc_borsa_analiz/core/mobil_onay.dart';
import 'package:hsc_borsa_analiz/core/mobil_onay_screen.dart';

class _SahteClient extends MobilOnayClient {
  MobilOnaySonuc listSonuc;
  MobilOnaySonuc approveSonuc;
  MobilOnaySonuc rejectSonuc = const MobilOnaySonuc(
      ok: true, status: 200, mesaj: 'Tamam', data: {'ok': true});
  MobilOnaySonuc killSonuc = const MobilOnaySonuc(
      ok: true,
      status: 200,
      mesaj: 'Tamam',
      data: {
        'ok': true,
        'kill_switch': true,
        'emirler': {
          'iptal_edilen': [
            {'order_id': 1}
          ],
          'iptal_edilemeyen': []
        }
      });
  int listCagri = 0;
  final List<String> approveCagri = [];
  final List<String> rejectCagri = [];
  int killCagri = 0;
  Duration gecikme = Duration.zero;

  _SahteClient({
    required this.listSonuc,
    this.gecikme = Duration.zero,
    this.approveSonuc = const MobilOnaySonuc(
        ok: true, status: 200, mesaj: 'Tamam', data: {'ok': true}),
  }) : super('127.0.0.1:8010');

  @override
  Future<MobilOnaySonuc> list() async {
    listCagri++;
    return listSonuc;
  }

  @override
  Future<MobilOnaySonuc> approve(String id) async {
    approveCagri.add(id);
    if (gecikme > Duration.zero) await Future<void>.delayed(gecikme);
    return approveSonuc;
  }

  @override
  Future<MobilOnaySonuc> reject(String id) async {
    rejectCagri.add(id);
    return rejectSonuc;
  }

  @override
  Future<MobilOnaySonuc> killSwitch() async {
    killCagri++;
    return killSonuc;
  }
}

MobilOnaySonuc _bekleyenListe() => const MobilOnaySonuc(
    ok: true,
    status: 200,
    mesaj: 'Tamam',
    data: {
      'ok': true,
      'gate': {'paper_only': true, 'live_allowed': false, 'verdict': 'NO-GO'},
      'kill_switch': false,
      'limit_takip': [
        {'sembol': 'BTC_TRY'},
        {'sembol': 'ETH_TRY'}
      ],
      'proposals': [
        {
          'id': 'p1',
          'symbol': 'BTC_TRY',
          'side': 'BUY',
          'qty': 0.01,
          'price': 100.0,
          'reason': 'test önerisi',
          'status': 'bekliyor'
        }
      ]
    });

MobilOnaySonuc _onaylanmisListe() => const MobilOnaySonuc(
    ok: true,
    status: 200,
    mesaj: 'Tamam',
    data: {
      'ok': true,
      'proposals': [
        {
          'id': 'p1',
          'symbol': 'BTC_TRY',
          'side': 'BUY',
          'qty': 0.01,
          'price': 100.0,
          'reason': 'test önerisi',
          'status': 'onaylandi'
        }
      ]
    });

MobilOnaySonuc _uzunListe() => const MobilOnaySonuc(
    ok: true,
    status: 200,
    mesaj: 'Tamam',
    data: {
      'ok': true,
      'gate': {'paper_only': true},
      'kill_switch': false,
      'proposals': [
        {
          'id': 'p1',
          'symbol': 'COK_UZUN_SEMBOL_ADI_1234567890_TRY',
          'side': 'BUY',
          'qty': 0.01,
          'price': 100.0,
          'reason': 'çok uzun gerekçe metni: dar ekranda satır kaydırmalı',
          'status': 'bekliyor'
        }
      ]
    });

Future<void> _darEkran(WidgetTester t, Brightness parlaklik) async {
  t.view.physicalSize = const Size(320, 640);
  t.view.devicePixelRatio = 1.0;
  addTearDown(t.view.resetPhysicalSize);
  addTearDown(t.view.resetDevicePixelRatio);
  final c = _SahteClient(listSonuc: _uzunListe());
  await t.pumpWidget(MaterialApp(
      theme: ThemeData(brightness: parlaklik),
      home: MobilOnayScreen(host: 'x', client: c)));
  await t.pumpAndSettle();
  expect(t.takeException(), isNull);
}

void main() {
  testWidgets('bekleyen öneri onaylanınca ekran yeni durumu gösterir',
      (t) async {
    final c = _SahteClient(
        listSonuc: _bekleyenListe(),
        approveSonuc: const MobilOnaySonuc(
            ok: true,
            status: 200,
            mesaj: 'Tamam',
            data: {'ok': true, 'paper': true, 'real_sent': false}));
    await t.pumpWidget(MaterialApp(home: MobilOnayScreen(host: 'x', client: c)));
    await t.pumpAndSettle();
    expect(find.textContaining('BTC_TRY'), findsOneWidget);
    expect(find.text('Durum: Bekliyor'), findsOneWidget);
    expect(find.text('Onayla'), findsOneWidget);
    // Onay sonrası listeyi yeni durumla döndür
    c.listSonuc = _onaylanmisListe();
    await t.tap(find.text('Onayla'));
    await t.pumpAndSettle();
    expect(c.approveCagri, ['p1']);
    expect(find.text('Durum: Onaylandı'), findsOneWidget);
    expect(find.textContaining('kağıt akışı tetiklendi'), findsOneWidget);
  });

  testWidgets('özellik kapalı / başarısız istekte ekranda açık hata var',
      (t) async {
    final c = _SahteClient(
        listSonuc: const MobilOnaySonuc(
            ok: false,
            status: 403,
            mesaj: 'Özellik kapalı (config.yaml mobile_actions.enabled=false).',
            data: {'ok': false, 'reason': 'ozellik_kapali'}));
    await t.pumpWidget(MaterialApp(home: MobilOnayScreen(host: 'x', client: c)));
    await t.pumpAndSettle();
    expect(find.textContaining('HATA: Özellik kapalı'), findsOneWidget);
    expect(find.text('Bekleyen emir yok.'), findsNothing);
  });

  testWidgets('acil durdurma iki adım ister ve Türkçe sonucu gösterir',
      (t) async {
    final c = _SahteClient(listSonuc: _bekleyenListe());
    await t.pumpWidget(MaterialApp(home: MobilOnayScreen(host: 'x', client: c)));
    await t.pumpAndSettle();
    await t.tap(find.text('ACİL DURDUR'));
    await t.pumpAndSettle();
    expect(find.text('Devam'), findsOneWidget);
    await t.tap(find.text('Devam'));
    await t.pumpAndSettle();
    // DURDUR yazılmadan son onay düğmesi kapalı.
    final son = find.widgetWithText(FilledButton, 'Durdur');
    expect(t.widget<FilledButton>(son).onPressed, isNull);
    await t.enterText(find.byType(TextField).last, 'DURDUR');
    await t.pump();
    await t.tap(find.text('Durdur'));
    await t.pumpAndSettle();
    expect(c.killCagri, 1);
    expect(find.textContaining('KILL_SWITCH yazıldı'), findsOneWidget);
    expect(find.textContaining('İptal edilen emir: 1'), findsOneWidget);
  });

  testWidgets('acil durdurma vazgeçilince çağrı gitmez', (t) async {
    final c = _SahteClient(listSonuc: _bekleyenListe());
    await t.pumpWidget(MaterialApp(home: MobilOnayScreen(host: 'x', client: c)));
    await t.pumpAndSettle();
    await t.tap(find.text('ACİL DURDUR'));
    await t.pumpAndSettle();
    await t.tap(find.text('Vazgeç'));
    await t.pumpAndSettle();
    expect(c.killCagri, 0);
  });

  testWidgets('durum kartı bekleyen sayısını ve modu gösterir', (t) async {
    final c = _SahteClient(listSonuc: _bekleyenListe());
    await t.pumpWidget(MaterialApp(home: MobilOnayScreen(host: 'x', client: c)));
    await t.pumpAndSettle();
    expect(find.textContaining('Bekleyen: 1'), findsOneWidget);
    expect(find.textContaining('Kağıt'), findsOneWidget);
    expect(find.textContaining('Kill switch: Kapalı'), findsOneWidget);
    expect(find.text('Limit takip: 2'), findsOneWidget);
  });

  testWidgets('işlem sürerken ikinci onay çağrısı gitmez', (t) async {
    final c = _SahteClient(
        listSonuc: _bekleyenListe(),
        gecikme: const Duration(milliseconds: 200));
    await t.pumpWidget(MaterialApp(home: MobilOnayScreen(host: 'x', client: c)));
    await t.pumpAndSettle();
    await t.tap(find.text('Onayla'));
    await t.pump(); // buton meşgul → disabled
    await t.tap(find.text('Onayla'), warnIfMissed: false);
    await t.pumpAndSettle();
    expect(c.approveCagri, ['p1']);
  });

  testWidgets('kill durumunda kırmızı uyarı bandı görünür', (t) async {
    final c = _SahteClient(
        listSonuc: const MobilOnaySonuc(
            ok: true,
            status: 200,
            mesaj: 'Tamam',
            data: {
              'ok': true,
              'gate': {'paper_only': true},
              'kill_switch': true,
              'proposals': []
            }));
    await t.pumpWidget(MaterialApp(home: MobilOnayScreen(host: 'x', client: c)));
    await t.pumpAndSettle();
    expect(find.byKey(const Key('kill_bandi')), findsOneWidget);
    expect(find.textContaining('KILL_SWITCH AKTİF'), findsOneWidget);
  });

  test('ulaşılamaz sunucuda çökmez, Türkçe hata döner', () async {
    // Flutter test bağlaması gerçek HttpClient isteğini 400'e çevirir; burada
    // ölçülen: istemci istisna fırlatmadan Türkçe hata sonucu döndürür.
    final c = MobilOnayClient('127.0.0.1:1');
    final r = await c.list();
    expect(r.ok, isFalse);
    expect(r.status, isNot(200));
    expect(r.mesaj, anyOf(contains('İstek başarısız'),
        contains('Bağlantı hatası')));
  });

  testWidgets('dar ekranda taşma yok — açık tema', (t) async {
    await _darEkran(t, Brightness.light);
  });

  testWidgets('dar ekranda taşma yok — koyu tema', (t) async {
    await _darEkran(t, Brightness.dark);
  });

  testWidgets('onay/reddet dokunma hedefi en az 44 px', (t) async {
    final c = _SahteClient(listSonuc: _bekleyenListe());
    await t.pumpWidget(MaterialApp(home: MobilOnayScreen(host: 'x', client: c)));
    await t.pumpAndSettle();
    expect(t.getSize(find.widgetWithText(FilledButton, 'Onayla')).height,
        greaterThanOrEqualTo(44));
    expect(t.getSize(find.widgetWithText(OutlinedButton, 'Reddet')).height,
        greaterThanOrEqualTo(44));
  });

  testWidgets('acil durdurma dokunma hedefi en az 44 px', (t) async {
    final c = _SahteClient(listSonuc: _bekleyenListe());
    await t.pumpWidget(MaterialApp(home: MobilOnayScreen(host: 'x', client: c)));
    await t.pumpAndSettle();
    expect(t.getSize(find.widgetWithText(FilledButton, 'ACİL DURDUR')).height,
        greaterThanOrEqualTo(44));
  });

  testWidgets('dar ekran + 1.3x yazı taşmaz', (t) async {
    t.view.physicalSize = const Size(320, 640);
    t.view.devicePixelRatio = 1.0;
    addTearDown(t.view.resetPhysicalSize);
    addTearDown(t.view.resetDevicePixelRatio);
    final c = _SahteClient(listSonuc: _uzunListe());
    await t.pumpWidget(MaterialApp(
        home: MediaQuery(
            data: const MediaQueryData(textScaler: TextScaler.linear(1.3)),
            child: MobilOnayScreen(host: 'x', client: c))));
    await t.pumpAndSettle();
    expect(t.takeException(), isNull);
  });
}
