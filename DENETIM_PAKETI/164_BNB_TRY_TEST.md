# BNB VE TL — GERÇEK VERİ TESTİ

BNB için borsapy veri yok; anahtarsız Binance public BNB/USDT mumları ve açık USD/TRY kuru kullanıldı. Gerçek emir gönderilmedi.

## BNB 1h · 1000 bar · USD/TRY 50.677

- Rejim filtreli (taker): net %-8.210451 · işlem 11 · DSR 0.25 · PBO 0.3
- Rejim filtreli (maker): net %-16.555003 · işlem 15 · DSR 0.253

## BNB 4h · 1000 bar · USD/TRY 50.677

- Rejim filtreli (taker): net %-17.637658 · işlem 17 · DSR 0.413 · PBO 0.05
- Rejim filtreli (maker): net %-23.899879 · işlem 23 · DSR 0.379

## TL (TRY)

Türk Lirası nakit para birimidir; alım-satım sinyali üretmez. Bakiyede tutulması tek başına kâr veya zarar demek değildir.

## Sınırlar ve yorum

- Public endpoint 2000 bar istense bile 1000 bar döndürüyor; BNB için uzun pencere doğrulaması yapılamadı.
- USD/TRY kurundan kaynaklanan ek maliyet modele dahil değil; gerçek koşullarda sonuç daha da kötü olabilir.
- Tüm adaylar komisyon sonrası net negatif; DSR eşik altında.

Karar: **NO-GO** — gerçek emir kapalı, `live_allowed=false`.

