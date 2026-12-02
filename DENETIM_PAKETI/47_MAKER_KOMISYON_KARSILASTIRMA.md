# MAKER / KOMİSYON KARŞILAŞTIRMASI — Meta 11. parti GÖREV4

Kaynak: web araması, Binance resmi ücret sayfası + bağımsız derlemeler (Kasım 2026).

| Borsa | Maker | Taker | BNB indirimi | Not |
|---|---|---|---|---|
| Binance global (Regular/VIP0) | %0,10 | %0,10 | %0,075 | Spot maker = taker; maker/taker ayrımı VIP 1'den başlar |
| Binance TR (bizim model) | %0,09 (varsayım) | %0,15 | yok | `maker = taker × 0,6` varsayımı; BNB indirimi modellenmedi |
| OKX (regular) | %0,08 | %0,10 | — | karşılaştırma referansı |

## Kritik bulgu
Bizim modeldeki **maker %0,09 varsayımı doğrulanmadı**. Binance TR'nin resmi
ücret tablosuna erişilemedi; global Binance'ta spot maker ve taker eşit (%0,10),
indirim yalnızca BNB ödemesiyle (%0,075) veya VIP ile oluyor. Yani bizim maker
avantajımız **muhtemelen fazla iyimser** — gerçek maliyet daha yüksek olabilir.

Bu, NO-GO kararını **daha da güçlendirir**: maliyet varsayımımız düşükse,
net zaten negatif olan sonuçlar daha da kötüdür.

## Karar
Maker oranını değiştirmedik (kanıt yok). v1.2 todo: Binance TR resmi fee tablosunu
doğrula. Canlı kapalı, brüt kâr yok.

_(Kaynak: ui/meta_tasks_batch11.py::MAKER_COMPARISON)_
