# P0-70b — trend takibi: iki yeni ölçüm (yayın YOK)

Tarih: 2026-12-16 · Betik: `scripts/p0_70b_trend_varyant.py` · Test: `tests/test_p0_70b_trend_varyant.py` (4 passed)

Veri: Binance TR halka açık klines, BTCTRY 4h, **6000 bar**, 2024-03-21 16:00 → 2026-12-16 12:00.
P0-69/P0-70 ile aynı gerçek kaynak ailesi; uydurma veri yok.
Fold: 8 fold walk-forward (purge 30, embargo 3). Maliyet: taker tur **0,60**, maker tur **0,40** puan.

## Sonuçlar

| Hipotez | Fold | OOS PF | DSR | PBO | OOS işlem | Ücret payı | Karar |
|---|---|---|---|---|---|---|---|
| (a) maker girişli trend, maliyet 0,40 | 8 | **0,1731** | **0,0062** | **0,500** | 8 | 0,2127 | **geçmedi** |
| (a') maker girişli trend, maliyet 0,60 (duyarlılık) | 8 | **0,1450** | **0,0041** | **0,500** | 8 | 0,2631 | **geçmedi** |
| (b) uzun ufuk / düşük işlem (min_hold 20-40, ATR 2,5-3,5) | 8 | **0,9521** | **0,0660** | **0,833** | 8 | 0,9030 | **geçmedi** |

Eşik: DSR ≥ 0,95 **ve** PBO ≤ 0,10. Üçü de geçmedi → **doğrulanmadı**.

Ek gözlemler:
- Her ölçümde OOS toplam 8 işlem: DSR/PBO için istatistiksel güç çok düşük.
- Foldlarda seçilen parametreler sabit değil (`seçim sabit=False`): parametre kararlılığı yok.
- Uzun ufuk varyantında ücret payı **0,903** — brüt sonucun neredeyse tamamı komisyona gidiyor.
- Maker maliyeti düşürmek PF'i 0,145 → 0,173 yapıyor; yine de 1'in çok altında.

## Karar

- Hiçbir varyant kapıyı geçmedi; **parametre yayınlanmadı**, `users/aktif_parametreler.json` oluşturulmadı.
- Eşik düşürülmedi. Sonradan parametre araması yapılmadı.
- Trend takibi ailesi bu veri/maliyetle doğrulanmış sayılmaz.
