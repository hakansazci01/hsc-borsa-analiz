# Taker komisyon farkı: repo %0,15 · Binance TR %0,20

Tarih: 2026-12-16 · Karar DEĞİŞMEDİ: `config.yaml` bilinçli olarak değiştirilmedi.

## Kanıt

- `config.yaml:68` → `commission_pct: 0.0015` (taker %0,15)
- `config.yaml:69` → `maker_commission_pct: 0.0010` (maker %0,10)
- `config.yaml:70-71` → slippage %0,10, spread %0,10
- `ui/fee_model.py` `from_config()` çıktısı (ölçüldü):

```
commission_pct        = 0.0015   (taker %0,15)
maker_commission_pct  = 0.0010   (maker %0,10)
round_trip_taker_pct  = 0.0060   (%0,60 tur)
round_trip_maker_pct  = 0.0040   (%0,40 tur)
```

Tur maliyeti = 2×komisyon + spread + 2×slippage:
`2×0,15 + 0,10 + 0,20 = %0,60`.

Kullanıcı bildirimi: Binance TR taker komisyonu **%0,20**. Bu oranla aynı formül:
`2×0,20 + 0,10 + 0,20 = %0,70` tur → repo modelinden **0,10 puan daha pahalı**.

> Not: %0,20 değeri kullanıcı bildirimidir; borsanın resmî ücret sayfası bu oturumda
> doğrulanmadı. `config.yaml` değiştirilmediği için kod bu farkı henüz uygulamıyor.

## Etki

- Her turda maliyet **0,10 puan** eksik hesaplanır. 10.000 TL nominalde tur başına **+10 TL** gizli maliyet.
- `basabas_fiyat` ve kâr eşiği olduğundan **düşük** çıkar: kâğıt üzerinde "kâr" görünen bir çıkış gerçekte zarar olabilir.
- P0-70 doğrulaması taker 0,60 ile koştu; 0,70 ile sonuç **daha da kötü** olur, "doğrulanmadı" kararı değişmez (iyileşme yönünde değil).
- Maker %0,10 değeri zaten gerçek Binance TR maker oranı olarak işaretli; fark taker tarafında.

## Karar gereken

- `commission_pct` %0,15'te mi kalsın (mevcut kâğıt/gerçek hesap) yoksa %0,20'ye mi çekilsin?
- Hesap gerçekten %0,20 ödüyorsa 0,20 daha muhafazakâr ve doğru; 0,15 kalmasi sonuçları iyimser gösterir.
- Karar Hakan'da: `config.yaml` değişikliği ayrı bir onay ister.
