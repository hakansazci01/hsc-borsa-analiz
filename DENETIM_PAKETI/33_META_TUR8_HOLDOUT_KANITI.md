# TUR 8 KONTROLÜNÜN GERÇEK VERİYLE KANITI — 24.11.2026

## Senaryo
7 turda aynı 500 bar 4h BTC_TRY verisi kullanıldı. Yeni ön kayıt kontrolü
`ui/preregistration.py` bu veriyi rezerve edip diğer hipotezlerin kullanımını
engellemeliydi.

## Ölçüm (gerçek veri)
```
FINGERPRINT e09bdd6fe15d85e53655...
REG   H6  True   []                        <- ilk kayıt kilitlendi
REUSE H2  False  ['holdout:data_already_used']
REUSE H3  False  ['holdout:data_already_used']
REUSE H4  False  ['holdout:data_already_used']
REUSE H5  False  ['holdout:data_already_used']
TEST_VALID True  []
FINAL NO-GO ['falsifier:net_not_positive', 'falsifier:trades_below_min',
             'falsifier:dsr_below_0.95', 'falsifier:pbo_above_0.1']
LIVE False
```

## Anlamı
Aynı veri üzerinde 5 farklı hipotez denemesi artık **sessizce yapılamıyor**;
her biri `holdout:data_already_used` ile reddediliyor. Bu, DSR'nin kapsamadığı
"tur üstü uyarlamalı overfit" (meta-overfitting) riskini doğrudan kapatır.
H6'nın gerçek sonucu da çürütme koşuluyla NO-GO veriyor; canlı izin YOK.
