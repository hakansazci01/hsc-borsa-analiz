# P0-70d — taker %0,20 maliyet duyarlılığı (karar DEĞİL, ölçüm)

Tarih: 2026-12-16 · Betik: `scripts/p0_70d_maliyet_duyarlilik.py` · Test: `tests/test_p0_70d_maliyet_duyarlilik.py` (3 passed)

Aynı gerçek Binance TR verisi (BTC 6000 bar, ETH 6000 bar, 4h), aynı 12 fold (purge 30, embargo 3),
aynı parametre ızgarası. Yalnız komisyon senaryosu değişti:

- `taker_0.15`: taker %0,15 → tur **0,60** puan; maker %0,10 → tur **0,40**
- `taker_0.20`: taker %0,20 → tur **0,70** puan; maker %0,10 → tur **0,40** (maker değişmez)

## Sonuçlar

| Veri | Hipotez | Senaryo | Maliyet | OOS PF | İşlem | DSR | PBO | Ücret payı | Karar |
|---|---|---|---|---|---|---|---|---|---|
| BTCTRY | trend (taker) | 0,15 | 0,60 | **1,7409** | 8 | 0,3446 | 0,8333 | 0,4038 | doğrulanmadı |
| BTCTRY | trend (taker) | 0,20 | 0,70 | **1,6309** | 8 | 0,3180 | 0,8333 | 0,4711 | doğrulanmadı |
| BTCTRY | maker giriş | 0,15 | 0,40 | **1,9911** | 8 | 0,3998 | 0,8333 | 0,2692 | doğrulanmadı |
| BTCTRY | maker giriş | 0,20 | 0,40 | **1,9911** | 8 | 0,3998 | 0,8333 | 0,2692 | doğrulanmadı |
| ETH_TRY | trend (taker) | 0,15 | 0,60 | **1,3224** | 10 | 0,2211 | 0,0000 | 0,4175 | doğrulanmadı |
| ETH_TRY | trend (taker) | 0,20 | 0,70 | **1,2775** | 10 | 0,2107 | 0,0000 | 0,4871 | doğrulanmadı |
| ETH_TRY | maker giriş | 0,15 | 0,40 | **1,4188** | 10 | 0,2431 | 0,0000 | 0,2783 | doğrulanmadı |
| ETH_TRY | maker giriş | 0,20 | 0,40 | **1,4188** | 10 | 0,2431 | 0,0000 | 0,2783 | doğrulanmadı |

## Yorum

- Taker oranı %0,15 → %0,20 olunca OOS PF düşüyor (BTC 1,741 → 1,631; ETH 1,322 → 1,278) ve ücret payı artıyor (BTC 0,404 → 0,471; ETH 0,418 → 0,487).
- Maker girişli varyantta tur maliyeti %0,10 maker oranıyla hesaplandığı için taker senaryosundan **etkilenmiyor** (iki satır aynı).
- Hiçbir satır eşiği geçmiyor (DSR < 0,95); PBO BTC'de 0,83. Karar değişmiyor: **doğrulanmadı**.
- Hangi oranın esas alınacağı Hakan'ın kararı; config değiştirilmedi.
