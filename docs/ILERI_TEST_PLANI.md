# Kağıt ileri test planı (5.3)

- **Kayıt:** `scripts/ileri_test_kaydi.py` her çağrıda karar satırı ekler:
  `users/ileri_test_kaydi.jsonl` → `{zaman, sembol, sinyal, neden, fiyat, varsayilan_parametre: "P0-70 trend"}`.
- **Özet:** `ozet()` 30 gün dolmadan "30 gün dolmadı", kayıt yoksa "kayıt yok" döner. 30 gün sonra
  backtest beklentisiyle karşılaştırma için gerçek fiyat verisi gerekir; bu betik veri/emir çekmez.
- **Sınırlar:** Zamanlayıcı yok, gerçek emir yok, `aktif_parametreler.json` yazılmaz, gerçek para bayrağı
  `allow_real_orders: false` kalır. Test: `tests/test_ileri_test_kaydi.py` 3 passed.
