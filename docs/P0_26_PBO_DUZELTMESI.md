# P0-26 — UZUN GEÇMİŞLE YENİDEN DOĞRULAMA + PBO DÜZELTMESİ

Dal `p0-edge-gate`, commit YOK. `allow_real_orders: false` değişmedi.
Eşikler DEĞİŞMEDİ: `ui/order_gate.py:50-56` (işlem ≥ 30, DSR ≥ 0.95,
PBO < 0.10, OOS > 0).

## Sonuç
**YAYIN YAPILMADI.** 6 gerçek koşumun hiçbiri dört kriteri birlikte sağlamadı.
`users/aktif_parametreler.json` OLUŞTURULMADI (doğrulandı: `ls` → yok).

## PBO düzeltmesi (değişen yer)
- Önce: `ui/edge_senkron.cscv_pbo` matrisi **test dilimi bar getirileriyle**
  kuruluyordu (`scripts/ilk_parametre_yayinla.py` eski sürüm, `_simule` bar
  getirisi döndürüyordu).
- Şimdi: `scripts/ilk_parametre_yayinla.py:129` `_pbo_islemsel` — matris
  **işlem (trade) getirileriyle** kurulur; konfig işlem sayıları farklı olduğu
  için en kısa seriye kırpılır ve kirpma `detay["kirpma"]` içinde raporlanır.
- Çağrı yeri: `:173` `islem_matrisi` (fold test diliminde her konfigin
  işlemleri), `:201` `_pbo_islemsel(islem_matrisi)`.
- `ui/edge_senkron.py` DEĞİŞMEDİ (fonksiyon aynı, girdi türü düzeldi).

## Uzun geçmiş (sayfalama)
`scripts/ilk_parametre_yayinla.py:60` `_uzun_gecmis`: borsapy/BTCTurk
`history(start, end, interval)` zaman pencereleriyle geriye doğru çağrılır
(`:55` pencereler: 5m 14 gün, 15m 30 gün, 1h 180 gün), parçalar birleştirilir,
yinelenen indeks atılır, son `hedef` mum alınır. Sağlayıcı tek istekte uzun
geçmişi kırptığı için 12000 mum ancak böyle çekilebildi.

## Koşum tablosu (gerçek sayılar)
`PYTHONPATH="backend;." ./.venv/Scripts/python.exe scripts/ilk_parametre_yayinla.py --all --limit 12000`

| Sembol | Aralık | Mum | Gerçek veri aralığı | OOS işlem | DSR | PBO | OOS | Aday |
|---|---|---|---|---|---|---|---|---|
| BTC_TRY | 5m | 12000 | 2026-10-24 05:35 → 2026-12-08 00:00 | 18 | 0.0009 | 0.7857 | yok | atr=1.2 grid=2.0 |
| BTC_TRY | 15m | 12000 | 2026-08-04 04:30 → 2026-12-08 00:00 | 28 | 0.0112 | 0.7897 | yok | atr=1.2 grid=1.0 |
| BTC_TRY | 1h | 12000 | 2025-07-26 00:00 → 2026-12-08 00:00 | 34 | 0.0012 | 0.6905 | -1.4005 | atr=1.2 grid=1.5 |
| ETH_TRY | 5m | 12000 | 2026-10-21 07:40 → 2026-12-08 00:00 | 22 | 0.0947 | 0.6032 | yok | atr=1.2 grid=2.0 |
| ETH_TRY | 15m | 12000 | 2026-08-02 23:30 → 2026-12-08 00:00 | 13 | 0.0005 | 0.7222 | yok | atr=1.2 grid=2.0 |
| ETH_TRY | 1h | 12000 | 2025-07-26 00:00 → 2026-12-08 00:00 | 73 | 0.1164 | 0.5476 | 0.0732 | atr=1.2 grid=0.5 |

Kapıyı geçen koşum: **0**.

Neden geçmedi (gerçek sayılarla):
1. DSR: en iyi 0.1164 (ETH_TRY 1h) — 0.95 eşiğinin çok altında. 12 denemenin
   çokluluk düzeltmesi sonrası OOS Sharpe şans düzeyinde.
2. PBO: 0.55–0.79 aralığında; eşik 0.10. Seçilen konfig OOS'ta yarıdan fazla
   durumda alt yarıda kalıyor (işlem getirileriyle ölçüldü).
3. İşlem sayısı: 3 koşum 30'un altında (18, 28, 13, 22); geçenlerde (34, 73)
   DSR/PBO yine yetersiz.
4. OOS beklentisi: 4 koşumda `ui.edge_senkron.oos_bolme` ≥10+10 bölme
   bulamadı; BTC 1h -1.40%, ETH 1h +0.07% (pozitif ama DSR/PBO kapıyı geçmez).

Çoklu deneme disiplini: `--all` çıktısı hiçbir koşumu "en iyi" diye işaretlemez.
Yayın kuralı `scripts/ilk_parametre_yayinla.py:310`: yalnız TAM 1 koşum dört
kriteri de sağlarsa yayın yapılır; 0 veya >1 ise yayın yok.

## Dosyalar
- `scripts/ilk_parametre_yayinla.py` — `:55` pencereler, `:60` sayfalama,
  `:129` işlemsel PBO, `:154` `kosum`, `:259` yayın, `:266` `main`,
  `:295-313` `--all` tablosu + tek-geçen kuralı.
- `tests/test_p0_26_pbo.py` — 12 test.
- `tests/test_p0_25_ilk_yayin.py` — iki test veri kaynağı değişikliğine uyarlandı
  (`_uzun_gecmis`), `kosum_id` beklentisi `p0_26:...` oldu.

## Test
- `tests/test_p0_26_pbo.py`: 12 passed (PBO elle doğrulanmış 0.0, kırpma,
  boş konfig, küçük seri, sayfalama, boş sağlayıcı, çoklu koşum yayın kuralı
  0/1/2 geçen, canlı kararın dosyayı okuması).
- Tam regresyon: 568 passed, 1 skipped, 0 failed.

## Açık maddeler
1. Canlı karar hâlâ durur: aktif parametre sürümü yok.
2. Bu ölçüm tasarımı (tek pozisyonlu grid + ATR stop, 12 kombinasyon,
   4 fold) kapıyı geçmiyor. Geçmesi için strateji/ızgara/veri tasarımı
   değişmeli — bu bir ürün kararı, eşik değişikliği değil.
3. İşlemsel CSCV, farklı işlem sayılarını ortak uzunluğa kırpıyor; kırpma
   miktarı raporda görünür ama klasik CSCV'in tam karşılığı değil.
