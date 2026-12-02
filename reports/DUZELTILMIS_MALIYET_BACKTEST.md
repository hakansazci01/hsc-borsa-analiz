# DÜZELTİLMİŞ MALİYETLE BACKTEST — Meta 12. parti GÖREV2

## Maliyet (resmi Binance Regular spot, Kasım 2026)
| Senaryo | Maker | Round-trip |
|---|---|---|
| Önceki varsayım (taker×0,6) | %0,09 | ~%0,48 |
| **Resmi (düzeltildi)** | **%0,10** | **%0,50** |
| BNB indirimli (%25) | %0,075 | %0,45 |

Not: `config.yaml` kesir biriminde `round_trip_cost_pct=0.006` = %0,6 (taker bazlı);
`ui/fee_corrected.py` yüzde biriminde %0,5 (maker bazlı). İkisi aynı şeyi farklı
birimde ifade eder; karışıklık yok, sadece birim farkı.

## Gerçek veri (BTC_TRY 4h, 500 bar)
- Grid simülasyonu: **54 işlem**, masraf dahil NET **-%0,116**
- Düzeltilmiş maliyetle tekrar: NET **-%0,216** (daha kötü, NO-GO daha güçlü)

## Karar
Maker varsayımı %0,09 → %0,10 düzeltildi. Net hâlâ negatif. Canlı kapalı.
Brüt kâr yok. Kaynak: `ui/fee_corrected.py` (5 test geçti).
