# TARİHSEL HATA KAYDI — AMM 3212

**Durum: TARİHSEL, güncel değil.**

`users/tr_scalper.log` içinde 20 hata satırı:
`code 3212 — Incorrect trigger price` (HSC-AMM SELL emri)
Zaman aralığı: **23.11.2026 22:29 – 22:39**

## Açıklama
Bu kayıtlar eski AMM stop-emir kodundan gelir. Mevcut kodda `triggerPrice`
alanı bulunmaz; emirler LIMIT (type 1) veya post-only (type 7) olarak gönderilir.
24.11.2026 tarihli tüm testlerde **hata kodu üretilmedi** (bkz. META_KOPRU/SONUC.md).

## Kural
Bu kayıtlar silinmez (denetim bütünlüğü için), ancak **TARİHSEL** olarak işaretlenir
ve güncel hata sayımına dahil edilmez. Yeni bir 3212 görülürse hemen DURAKLAT
ve logla (bkz. ui/cost_deviation_guard.py mantığı).
