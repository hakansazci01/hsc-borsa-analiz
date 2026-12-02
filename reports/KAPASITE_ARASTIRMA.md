# KAPASİTE / PİYASA ETKİSİ ARAŞTIRMASI — ₺506 için etki yok

## Kaynaklar (internet)
- Toth vd. (2011), Bouchaud: `MI(Q) = Y·σ·(Q/V)^δ`, δ≈0,5
- Bitcoin 1M metaorder analizi (arXiv 1412.4503): **Y≈0,9, δ≈0,5**, 4 decade
- Almgren et al. (2005): geçici etki ~3/5 güç
- quants.wiki: kapasite `Q/V = (A/(Y·σ))²`

## Gerçek BTC_TRY ölçümü
| Ölçüm | Değer |
|---|---|
| Günlük ortalama hacim (₺) | ~80.545.005 |
| Günlük volatilite | %2,299 |
| ₺506 emrin piyasa etkisi | **0,519 bp** (<1 bp → ihmal edilebilir) |

## Sonuç
₺506 sermaye için piyasa etkisi **0,52 bp** — grid maliyeti %0,50 (50 bp) ile
karşılaştırıldığında **100 kat daha küçük**. Yani:

> **Sorun kapasite değil, eksik olan edge.**

Bu, önceki NO-GO gerekçelerine (HAC p=0,052, PBO 0,333, Holm, adverse selection
-%0,648) bir yenisini ekler: küçük sermaye likidite kısıtı yüzünden değil,
istatistiksel edge olmadığı için kâr etmiyor.

Kod: `ui/capacity_impact.py`, 3 test geçti. Canlı kapalı, brüt kâr yok.
