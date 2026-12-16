# GRID Dayanıklılık + PBO/DSR

Tarih: 2026-12-15 13:20 · Veri: borsapy günlük · Sermaye 506 TL

**NO-GO**: Salt ölçüm; emir üretmez, kapıyı açmaz.

Varyantlar (GRID seviye setleri): (0.01, 0.02), (0.02, 0.03), (0.01, 0.02, 0.03), (0.005, 0.01, 0.02), (0.02,), (0.03,)

## Hisse bazında varyant dayanıklılığı

| Hisse | Pozitif varyant | Ort. net TL | Std TL |
|---|---|---|---|
| THYAO | 6/6 | +226.5 | 50.2 |
| GARAN | 6/6 | +262.9 | 57.6 |
| AKBNK | 6/6 | +307.0 | 70.7 |
| ASELS | 6/6 | +92.3 | 23.1 |
| SISE | 6/6 | +89.8 | 25.8 |
| EREGL | 3/6 | +1.7 | 1.8 |
| TUPRS | 6/6 | +48.1 | 20.8 |
| KCHOL | 6/6 | +190.4 | 28.2 |
| SAHOL | 6/6 | +216.6 | 54.1 |
| BIMAS | 6/6 | +84.8 | 25.0 |
| YKBNK | 6/6 | +265.1 | 57.8 |
| ISCTR | 6/6 | +201.8 | 67.1 |
| HALKB | 6/6 | +2785.3 | 56.0 |
| VAKBN | 6/6 | +148.1 | 24.1 |
| PETKM | 6/6 | +186.8 | 60.8 |
| PGSUS | 6/6 | +359.6 | 102.0 |
| TAVHL | 6/6 | +269.1 | 59.2 |
| FROTO | 6/6 | +221.7 | 37.0 |
| TOASO | 6/6 | +84.8 | 19.7 |
| ARCLK | 6/6 | +49.6 | 6.2 |
| VESTL | 6/6 | +187.2 | 62.1 |
| KOZAL | 6/6 | +122.6 | 36.8 |
| ODAS | 6/6 | +95.1 | 12.8 |
| ENJSA | 6/6 | +56.7 | 16.9 |
| ZOREN | 6/6 | +177.3 | 44.7 |
| TTKOM | 6/6 | +83.4 | 26.8 |
| TCELL | 6/6 | +4377.0 | 1205.5 |
| MGROS | 6/6 | +6806.5 | 7462.1 |
| AEFES | 6/6 | +203.2 | 54.4 |

## Aşırı-uyum istatistikleri

- **PBO (CSCV)**: 0.0
- **DSR (şişirilmiş Sharpe)**: 0.981

## Kuyruk dolum duyarlılığı

İyimser dolum varsayımı (p=1,0) yerine gerçekçi dolum olasılıkları
(ui.queue_fill_model.backtest_correction; 60 bps maliyet):

| Dolum olasılığı | Pozitif hisse | Ort. net (bps) |
|---|---|---|
| 1.0 | 29/29 | +11489.5 |
| 0.7 | 29/29 | +8042.7 |
| 0.5 | 29/29 | +5744.8 |
| 0.3 | 29/29 | +3446.9 |

Yorum: PBO düşük (<0,5) iyi; DSR yüksek (>0,95) iyi. Eşik geçilse bile
gerçek emir için ek kanıt ve insan arm anahtarı gerekir.
