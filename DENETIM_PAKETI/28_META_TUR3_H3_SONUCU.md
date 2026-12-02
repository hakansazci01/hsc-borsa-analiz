# META TUR 3 — H3 (%3 ARALIK) GERÇEK VERİ TESTİ — 24.11.2026

## Protokol
H2 RED sonrası Meta H3 üretti: aralık %1,5 → %3,0, recenter açık, 4 kademe.
Beklenen net: döngü %0,9 → %2,4, 4h toplam -%0,046 → >0.
Çürütme: 4h 500 bar fee dahil net ≤ 0 ise RED.

## Ölçüm (gerçek BTC_TRY, 500 bar, fee+yay+kayma düşülmüş, recenter AÇIK)
| interval | gap | işlem | net % | PF | recenter |
|---|---|---|---|---|---|
| 15m | 1.5% | 14 | -0.923 | 0.47 | 3 |
| 15m | 3.0% | 5 | **+1.617** | 6.57 | 0 |
| 1h | 1.5% | 35 | -0.897 | 0.44 | 5 |
| 1h | 3.0% | 9 | -5.737 | 0.04 | 2 |
| 4h | 1.5% | 59 | -0.046 | 0.96 | 7 |
| 4h | 3.0% | 19 | **-1.262** | 0.47 | 3 |

## Karar: **RED**
Meta'nın çürütme koşulu gerçekleşti (4h net -1.262% ≤ 0). 15m'de +%1,617
görünse de 5 işlem < 30 minimum, bu bir kenar DEĞİL gürültüdür.

## Aile sayacı
`grid_geometry`: **2 red** (H2 recenter, H3 aralık). Protokol: 3. redde aile
değişir. OpenCode tavsiyesi: `execution_timing` (maker emir / post-only) veya
`cost_model` ailesine geç — çünkü mevcut backtest fill modeli taker gibi
slippage varsayıyor, oysa sistemde `fast_maker.py`/`post_only` zaten var.
