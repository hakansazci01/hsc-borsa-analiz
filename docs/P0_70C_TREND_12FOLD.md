# P0-70c — trend takibi: 12 fold + ikinci veri (yayın YOK)

Tarih: 2026-12-16 · Betik: `scripts/p0_70c_trend_12fold.py` · Test: `tests/test_p0_70c_trend_12fold.py`

Aynı gerçek kaynak ailesi (Binance TR klines), aynı maliyet modeli (taker tur 0,60 / maker tur 0,40 puan),
aynı walk-forward (purge 30, embargo 3). **12 fold.** İki veri: BTCTRY (10000 bar) ve ETHTRY (7000 bar).
Eşik değişmedi: DSR ≥ 0,95 ve PBO ≤ 0,10.

## Sonuçlar

| Ölçüm | Bar | Fold | OOS PF | İşlem | DSR | PBO | Ücret payı | Karar |
|---|---|---|---|---|---|---|---|---|
| BTCTRY-taker | 10000 | 12 | **0,4040** | 11 | **0,0160** | 0,0516 | 0,3237 | **doğrulanmadı** |
| BTCTRY-maker | 10000 | 12 | **0,4619** | 11 | **0,0236** | 0,0516 | 0,2752 | **doğrulanmadı** |
| ETHTRY-taker | 7000 | 12 | **1,0099** | 10 | **0,1487** | 0,3968 | 0,9656 | **doğrulanmadı** |
| ETHTRY-maker | 7000 | 12 | **1,1087** | 10 | **0,1723** | 0,3968 | 0,6437 | **doğrulanmadı** |

Notlar:
- BTC tarafında OOS PF 1'in altında; ETH tarafında PF ~1 ama DSR 0,15/0,17 (eşik 0,95).
- **ETH PBO neden yoktu:** işlem-düzeyi matriste bazı konfiglerin OOS işlemi hiç yoktu; `ui/edge_senkron.py:213-217` eşit uzunluk ister ve `p0_69:259-262` boşsa `None` döndürür. Artık PBO **fold düzeyinde** hesaplanıyor: her konfig tam 12 değer taşır (işlem yoksa 0,0). Böylece ETH PBO = 0,3968 üretildi.
- BTC PBO yöntem değişikliğiyle 0,377 → 0,0516 oldu; işlem-düzeyi değer `pbo_islem_duzeyi` alanında saklanır. Eşik aynı (≤0,10); BTC PBO'yu geçse de DSR 0,016 < 0,95 olduğu için karar değişmez.
- ETH ücret payı taker'da 0,966: brüt kazancın neredeyse tamamı komisyona gidiyor.
- Fold seçimleri sabit değil; parametre kararlılığı yok.
- Hipotez doğrulanmadı; **parametre yayınlanmadı**, `users/aktif_parametreler.json` oluşturulmadı.
