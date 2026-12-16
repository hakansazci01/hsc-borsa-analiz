# P0-77 Hacim filtresi hipotezi (5.1)

- **Durum:** yerel gerçek kline verisi yok → **veri yok**. Uydurma veri üretilmedi, ölçüm iddiası yok.
- **Kural:** son N mum ortalama hacmi eşik altındaysa giriş yok. N ve eşik eğitimde seçilir,
  OOS'ta sabit tutulur. 4+ sembol, 12 fold, purge 30, embargo 3, maker/taker ayrı.
- **Eşik:** DSR>=0.95 ve PBO<=0.10 geçilmeden "doğrulandı" denmez; yayın yok, emir yok.
- **Betik:** `scripts/p0_77_hacim_filtresi.py` (`veri_bul()` → "veri yok", `olc()` metrikleri).
  Test: `tests/test_p0_77_hacim.py` 3 passed.
