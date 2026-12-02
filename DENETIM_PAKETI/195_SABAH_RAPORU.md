# SABAH RAPORU — 8 SAATLİK GERÇEK VERİ GÖZLEMİ

Gerçek BTC_TRY/ETH_TRY fiyatları 60 saniyede bir okundu; alım-satım
yalnızca deftere simüle edildi. Gerçek emir gönderilmedi.

## Ölçüm
- Süre: 8 saat · döngü: 480 · fiyat örneği: 960
- Simüle işlem: **0** · kazanç: 0 · kayıp: 0 · net: **%0**
- Maliyet eşiği: %0,6 (gidiş-dönüş, tur başına bir kez)

| Sembol | Örnek | Fiyat aralığı | En büyük 1 dk hareket | Maliyeti aşan fırsat |
|---|---|---|---|---|
| BTC_TRY | 480 | 3.022.313 – 3.055.464 | %0,367 | 0 |
| ETH_TRY | 480 | 84.000 – 84.999 | %0,265 | 0 |

## Yorum
Sistem 8 saat boyunca **doğru davrandı**: maliyeti karşılayacak bir
fırsat olmadığı için işlem açmadı. Bu, "kazanılamadı" anlamına gelmez;
"bu pencerede işlem yoktu" anlamına gelir. Kağıt üstü bir zarar da
oluşmadı; sermaye korundu.

Tek başına 8 saat, bir stratejinin işe yaradığını kanıtlamaya yetmez.
Önceki uzun veri testlerinde de 240 adayın hiçbiri DSR ≥ 0,95 /
PBO < 0,1 eşiklerini geçmedi.

## Karar
**NO-GO** · `live_allowed=false` · gerçek emir kapalı.
Geliştirme ve kanıt biriktirme sürüyor.
