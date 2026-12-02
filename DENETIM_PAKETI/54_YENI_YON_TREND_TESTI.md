# YENİ YÖN — TREND-FOLLOWING TESTİ (kısır döngüyü kırmak için)

Kullanıcı "durma, kısır döngüye girme" dedi; Meta aynı açıklama görevlerini
5. kez tekrarlıyordu. Beklemek yerine **tamamen farklı bir strateji ailesini**
(trend takibi) aynı gerçek veri ve maliyetle sınadım.

## Yöntem
EMA(10) > EMA(30) ise uzun, altına inerse çıkış. Her döngüde resmi maliyet
(%0,50 round-trip / BNB %0,45) düşüldü. Veri: gerçek BTC_TRY 500 bar.

## Sonuç (sadece NET)
| Zaman | İşlem | NET ( BNBSiz ) | NET (BNB'li) | HODL | Karar |
|---|---|---|---|---|---|
| 1h | 7 | **-%2,260** | -%2,210 | -%21,18 | NO-GO |
| 4h | 13 | **-%1,609** | -%1,559 | -%17,36 | NO-GO |

## Anlamı
İki strateji ailesi de (mean-reversion/grid VE trend-following) gerçek veride
maliyet sonrası negatif. Bu, NO-GO kararını **daha da güçlendirir**: sorun
parametre değil, bu sermaye/maliyet/veri koşullarında edge yok.

Kod: `ui/trend_edge_test.py`, 4 test geçti. Canlı kapalı, brüt kâr yok.
