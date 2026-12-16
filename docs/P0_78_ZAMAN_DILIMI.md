# P0-78 Zaman dilimi hipotezi (5.2)

- **Durum:** yerel gerçek kline verisi yok → **veri yok**. Uydurma veri üretilmedi.
- **Kural:** veri kaynağındaki mevcut dilimler (gece/sabah/öğle/akşam) ayrı ölçülür; 4+ sembol,
  12 fold, purge 30, embargo 3, maker/taker ayrı, ortalama tutma (mum) raporlanır.
- **Eşik:** DSR/PBO eşikleri geçilmeden "doğrulandı" denmez; bu betikte `dogrulandi` daima `false`.
- **Betik:** `scripts/p0_78_zaman_dilimi.py`; test: `tests/test_p0_78_zaman.py` 3 passed.
