# META AI TUR 2 — GRID RECENTER HİPOTEZİ — 24.11.2026

## Protokol
Meta'nın 5 maddelik protokolü uygulandı: OpenCode ham veri verdi, Meta TEK
hipotez üretti. `ui/meta_loop.py` durum makinesi kaydı: H2 / aile `grid_geometry`.

## Meta'nın cevabı (aynen)
```
YANIT:
Hipotez: 4 kademe %1,5 gridin sorunu kenar değil, band dışı kalınca ölmesidir.
BTC_TRY %6 bandı hızla terk eder, grid boşta kalır, işlem sayısı 30 altında kalır.
Tek değişen parametre: Recenter = AÇIK, fiyat band dışına çıkarsa merkez yeni
fiyata taşınır, kademe ve aralık aynı kalır.
Beklenen net etki: Ölü süre sıfırlanır, işlem sayısı 100 üstüne çıkar, döngü
başına fee sonrası net +%0,9 korunur.
Çürütme koşulu: 100 döngü paper testte fee sonrası net küçük eşit 0 veya DSR
küçük 0,5 ise RED.
::BITTI
```

## OpenCode değerlendirmesi
Mevcut `grid_strategy.range_exit_rule()` band dışında `close_all=True` ve
`new_layer_allowed=False` diyor — yani grid gerçekten "ölüyor". Meta'nın
recenter önerisi **aralığı genişletmediği** için `auto_widen` yasağını ihlal
etmiyor; yalnızca referans fiyatı kaydırıyor. Ancak bu, doğrulanmamış bir kâr
iddiasıdır — `grid_research.py` ile GERÇEK veride test edilmeden kabul
edilmeyecek (protokol madde 3-4).
