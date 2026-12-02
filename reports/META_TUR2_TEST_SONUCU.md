# META TUR 2 — RECENTER HİPOTEZİ GERÇEK VERİ TESTİ — 24.11.2026

## Protokol kaydı
- Hipotez ID: **H2**, aile: `grid_geometry`
- `ui/meta_loop.py` durumu: hipotez kaydedildi, sonuç **RED**
- Sonuç vektörü: `[H2, RED, net≤0, 8-59 döngü, tıkanıklık=eşik altı net]`

## Meta'nın iddiası vs ölçüm
| İddia | Ölçüm (gerçek BTC_TRY, 500 bar, fee+kayma düşülmüş) |
|---|---|
| İşlem sayısı 100 üstüne çıkar | 1h 8→35, 4h 9→59 (artış var, 100 YOK) |
| Döngü başına net +%0,9 korunur | 15m +0.548→**-0.923**, 1h -8.46→**-0.897**, 4h -6.38→**-0.046** |
| Çürütme: net ≤ 0 veya DSR<0.5 → RED | **net ≤ 0 → RED** |

## Ham ölçüm tablosu
```
interval  recenter  trades  net_expectancy%  PF      recenter_events
15m       False     12      +0.548           2.45    0
15m       True      14      -0.923           0.468   3
1h        False     8       -8.462           0.050   0
1h        True      35      -0.897           0.441   5
4h        False     9       -6.379           0.072   0
4h        True      59      -0.046           0.955   7
```

## Sonuç
Meta'nın "recenter kârı kurtarır" hipotezi **RED** — kendi çürütme koşuluyla.
Ancak yan etki değerli: 4h'de zarar -%6,38'den -%0,05'e indi (dokunulabilir
iyileşme). Recenter özelliği `simulate_grid(recenter=True)` olarak eklendi,
varsayılan KAPALI ve edge onayı YOK. Canlı mod etkilenmedi.

Protokol madde 5 gereği: aynı ailede 1. red → **yeni hipotez** (aile değişimi
için 3 red gerekli). Meta'ya geri bildirim gönderildi.
