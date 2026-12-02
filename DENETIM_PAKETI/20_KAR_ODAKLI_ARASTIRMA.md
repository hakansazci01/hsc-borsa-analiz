# KÂR ODAKLI ARAŞTIRMA SONUCU — GERÇEK BINANCE TR VERİSİ

Tarih: 24.11.2026 · Kaynak: `ui.grid_research.research()` → borsapy / BTCTurk (`BTC_TRY`),
global Binance **kullanılmadı**. Tüm işlemlerde komisyon (gidiş+dönüş), spread ve kayma
düşüldü; brüt kâr "kazanan" sayılmadı.

## 1. Ne yapıldı?

- Sistem artık **kâr odaklı bir edge avcısı** ile donatıldı: `ui/grid_research.py` gerçek TR
  mumlarını okur, ATR'den grid aralığı türetir, sermaye + minimum emirden katman sayısını
  hesaplar, **walk-forward** (train/test + purge/embargo) ile her kombinasyonu test eder ve
  başarılı **ve başarısız** her denemeyi `trial_ledger`'a yazar.
- `ui/profit_engine.py`: maliyet-farkındalıklı döngü filtresi (edge ≥ 3× maliyet), kanıt +
  imzalı haftalık denetim olmadan büyüme yasağı, `growth_allowed` her durumda False.
- `ui/meta_bridge.py`: Meta'dan gelen her öneriyi 6 kapıdan doğrular; `enable_live=true`
  tüm kanıtlar olsa bile reddedilir.

## 2. Gerçek veri sonuçları

| Zaman dilimi | Kombinasyon | Edge | DSR | PBO | Neden NO-GO |
|---|---|---|---|---|---|
| 15 dk | 9 | ❌ | 0,171 | ölçülemedi | test net beklenti ≤ 0, DSR < 0,95, PBO ≥ 0,10, işlem < 30 |
| 1 saat | 9 | ❌ | 0,023 | ölçülemedi | aynı |
| 4 saat | 9 | ❌ | 0,441 | ölçülemedi | aynı |
| 1 gün | 0 | ❌ | — | — | 31 bar yetersiz |

En iyi kontrat (doğrulandı ama kârlı değil): `BTC_TRY`, aralık %0,6, 1 katman,
sermaye ₺506,33, katman bütçesi ₺101,27, tur maliyeti %0,6, martingale yok, aralık
otomatik genişlemiyor. **Kontrat geçerli, edge yok.**

## 3. Neden kâr etmiyor? (matematiksel gerçek)

- Tur maliyeti **%0,6** (komisyon %0,3 + spread %0,1 + kayma %0,2).
- 15 dk ATR/Close medyanı **%0,45** → grid aralığı maliyetin altında kalıyor;
  fiyat bir kademeden diğerine gitmeden komisyonu yiyor.
- 4 saatte DSR 0,441'e çıkıyor ama hâlâ < 0,95 ve işlem sayısı < 30.
- Daha geniş aralık denemek, trade sayısını daha da azaltıyor → istatistiksel kanıt imkânsız.

**Bu bir kod hatası değil; mevcut sermaye + maliyet + veri penceresinde edge yok.**

## 4. Kâr odaklı olmak için gerçekten gerekenler

1. **Daha düşük maliyet:** maker emirlerle komisyon indirimi veya düşük ücretli TR venues;
   olmadan %0,6'lık tur maliyeti küçük grid'i yer.
2. **Daha büyük örneklem:** ≥30 işlem ve ≥2 piyasa rejimi (internet kaynaklarıyla uyumlu);
   bugün 15m/1h/4h hiçbirinde 30 işlem yok.
3. **Daha uzun/uygun veri:** lisanslı anlık TR verisi veya daha uzun geçmiş; ücretsiz kaynak
   15 dk gecikmeli ve 1 günlük veri yetersiz.
4. **Paper kanıtı:** 14 günlük rapor bilgi amaçlı; GO için ≥30 döngü + net > 0 + rejim + imza.
5. **Sermaye:** ₺506 ile ₺5 min emir, grid kademelerini sınırlıyor; Edge gelmeden sermaye
   büyütülmez.

## 5. Karar

**EDGE_FOUND = False · LIVE = False · GROWTH = False · NO-GO korunuyor.**

Sistem kâr üretmiyor; **kârı arıyor ve yoksa duruyor**. Meta ile birlikte çalışırken bu
sonuçları değiştirmek için öneri gelebilir; her öneri `meta_bridge.validate_proposal()` ile
kapılara göre kabul/red edilir, kod + test + log kanıtıyla uygulanır. Kâr iddiası, kanıt
olmadan asla üretilmez.
