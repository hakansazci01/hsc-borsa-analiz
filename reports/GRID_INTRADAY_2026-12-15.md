# GRID Dayanıklılık + PBO/DSR

Tarih: 2026-12-15 13:23 · Veri: borsapy günlük · Sermaye 506 TL

**NO-GO**: Salt ölçüm; emir üretmez, kapıyı açmaz.

Varyantlar (GRID seviye setleri): (0.01, 0.02), (0.02, 0.03), (0.01, 0.02, 0.03), (0.005, 0.01, 0.02), (0.02,), (0.03,)

## Hisse bazında varyant dayanıklılığı

| Hisse | Pozitif varyant | Ort. net TL | Std TL |
|---|---|---|---|
| THYAO | 0/6 | -0.3 | 0.8 |
| GARAN | 2/6 | +4.0 | 6.5 |
| AKBNK | 0/6 | -67.3 | 7.5 |
| ASELS | 5/6 | +47.2 | 34.7 |
| SISE | 0/6 | -86.3 | 17.0 |
| EREGL | 5/6 | +30.6 | 31.7 |
| TUPRS | 3/6 | +14.7 | 36.7 |
| KCHOL | 0/6 | -61.6 | 9.0 |
| SAHOL | 0/6 | -94.3 | 7.9 |
| BIMAS | 0/6 | -0.7 | 1.5 |

## Aşırı-uyum istatistikleri

- **PBO (CSCV)**: 0.029
- **DSR (şişirilmiş Sharpe)**: 0.153

## Kuyruk dolum duyarlılığı

İyimser dolum varsayımı (p=1,0) yerine gerçekçi dolum olasılıkları
(ui.queue_fill_model.backtest_correction; 60 bps maliyet):

| Dolum olasılığı | Pozitif hisse | Ort. net (bps) |
|---|---|---|
| 1.0 | 4/10 | -106.6 |
| 0.7 | 4/10 | -74.6 |
| 0.5 | 4/10 | -53.3 |
| 0.3 | 4/10 | -32.0 |

Yorum: PBO düşük (<0,5) iyi; DSR yüksek (>0,95) iyi. Eşik geçilse bile
gerçek emir için ek kanıt ve insan arm anahtarı gerekir.
