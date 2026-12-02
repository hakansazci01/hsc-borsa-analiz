# REJİM FİLTRELİ STRATEJİ RAPORU

Rejim filtresi (trendde işlem, yatayda sessiz), oynaklık eşiği ve taker/maker maliyeti gerçek fiyatlarla walk-forward ölçüldü. Gerçek emir gönderilmedi.

- BTC_TRY 1h taker: net %-24.798175 · işlem 8 · pozitif fold 0/7 · DSR 0.174
- BTC_TRY 1h maker: net %-22.089435 · işlem 9 · pozitif fold 1/7 · DSR 0.251
- BTC_TRY 4h taker: net %-5.802724 · işlem 11 · pozitif fold 3/7 · DSR 0.493
- BTC_TRY 4h maker: net %-6.441961 · işlem 13 · pozitif fold 2/7 · DSR 0.551
- ETH_TRY 1h taker: net %-21.640283 · işlem 13 · pozitif fold 0/7 · DSR 0.299
- ETH_TRY 1h maker: net %-22.267453 · işlem 17 · pozitif fold 0/7 · DSR 0.284
- ETH_TRY 4h taker: net %1.807799 · işlem 13 · pozitif fold 4/7 · DSR 0.885
- ETH_TRY 4h maker: net %-0.803263 · işlem 17 · pozitif fold 4/7 · DSR 0.631

## Pencere duyarlılığı (ETH 4s)

- 1000 bar: net +%1,81 · DSR 0,885 · 13 işlem → ilk bakışta umutlu.
- 1500 bar: net -%22,72 · DSR 0,359 · PBO 0,143.
- 2000 bar: net -%56,12 · DSR 0,397 · PBO 0,343.

**Yorum:** Kısa pencerede görünen pozitif sonuç, veri uzatılınca kayboldu. Bu, kuralın gerçek bir üstünlüğü değil, veri penceresine aşırı uyum (overfitting) olduğunu gösterir. DSR/PBO bu hatayı yakaladı; GO verilmedi.

Karar: **NO-GO** — gerçek emir kapalı, `live_allowed=false`.

