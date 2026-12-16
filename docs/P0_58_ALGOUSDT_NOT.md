# P0-58 — ALGOUSDT −101 puan işlem notu

Tarih: 2026-12-16 · Kaynak: `users/olasilik_motor_ledger.jsonl` (append-only defter)

## Kanıt

- Defter **satır 316** (AL): `symbol=ALGOUSDT`, `price=6.5163`, `probability=0.684257`, `cost_pct=0.6`; `entry_price/qty/net_tl` alanları **yok**.
- Defter **satır 317** (SAT): `symbol=ALGOUSDT`, `net_pct=-101.011134`, `reason=izleyen_stop`, `cost_pct=0.6`; `price/qty/net_tl/entry_price` alanları **null**.
- `HATA_VE_DENETIM_LOGU.md:308`: "ALGOUSDT giriş 6.5163 iken seri bir turda ~0'a düşüp −%101 net yazdı … Gross −%100,4 fiziken imkânsız; veri hatası … `fiyat_saglikli()` eklendi … tek işlem toplam −%313,18'in ~%32'si".
- `ui/olasilik_motor.py:355` `fiyat_saglikli()`; `:397` `azami_zarar_kontrolu()`; giriş risk tavanı `:1093-1107`.

## Bulgular (ölçülebilen / ölçülemeyen)

- **Ölçülemedi:** "kasanın %28,5'i" — defter satırında `qty` ve `net_tl` yok; kasa oranı bu kayıttan hesaplanamaz. Kanıtlı olan: net −%101,011 ve raporun "toplam −%313,18'in ~%32'si" ifadesi (kasanın yüzdesi değil, toplam zararın payı).
- **Kök neden:** fiyat serisinin bir turda ~0'a düşmesi (veri hatası) ve izleyen stop'un bu bozuk fiyatla satması. −%100'ün üzeri, komisyonun da eklendiğini gösterir.
- **Boyut kapısı neden engellemedi:** girişteki kontroller *giriş anındaki* stop mesafesini ve nominali sınırlar; çıkış fiyatı çökerse gerçekleşen zarar pozisyonun tamamına yaklaşabilir. Ayrıca pozisyon birden çok ekleme/kurtarma ile büyüyebilir; birikimli nominal için tek bir üst sınır yoktu.

## Yapılan

- `ui/islem_boyut_kapisi.py`: ALIM öncesi fail-closed kapı.
  - `0 < stop < fiyat` değilse RED; stop mesafesi `min_stop_pct`'den darsa RED.
  - `risk = qty×(fiyat−stop)` / kasa > `max_trade_loss_pct` → RED.
  - `nominal = qty×fiyat` / kasa > `max_trade_notional_pct` → RED.
  - Sayı/stop bilinmiyorsa RED; config bozuksa güvenli varsayılan.
- `config.yaml` risk: `max_trade_loss_pct: 0.02`, `max_trade_notional_pct: 0.25`, `min_stop_pct: 0.001`.
- Çağrı: `ui/tr_scalper.py` `buy` (emir öncesi) ve `ui/olasilik_motor.py` `ke.place_auto` öncesi.
- Test: `tests/test_p0_58_islem_boyutu.py`.

## Kalan risk

- Eski defter satırı geriye dönük düzeltilmedi (kanıt bütünlüğü).
- `fiyat_saglikli()` çıkış kotasyonunu korur; yine de borsa gerçekten çökerse zarar pozisyon büyüklüğü kadardır → nominal tavanı asıl korumadır.
- `engine.place_buy` (paper/micro) bu kapıyı henüz çağırmıyor; orada stop bilgisi girişte yok.
