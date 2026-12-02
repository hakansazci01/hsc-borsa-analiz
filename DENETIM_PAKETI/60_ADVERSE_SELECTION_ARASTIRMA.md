# ADVERSE SELECTION / NEGATIVE DRIFT — yeni araştırma bulgusu

## Kaynaklar (internet, Kasım 2026)
- **Albers, Cucuringu, Howison, Shestopaloff (2025)** — Binance BTC perpetual
  canlı deneyi: 232.897 maker emri → 127.051 dolum, 105.846 iptal.
  Dolum olasılığı ile dolum sonrası getiri **negatif korelasyonlu**.
  Beklenen getiri ~**-0,8 bp** (rebate sonrası ~-0,3 bp).
  Sürekli quote stratejisi 3 günde ~%60 kayıp, Sharpe **-109**.
- **DeLise (2024)** "The Negative Drift of a Limit Order Fill" — limit emir
  dolumları aleyhe fiyat hareketiyle çakışır; teorik ve ampirik kanıt.
- **Menkveld (2013)** adverse selection; **Foucault vd. (2016b)** toxic arbitrage.
- **Queuing and inventories in limit order markets** — kuyruk pozisyonu adverse
  selection riskini artırır.

## Eksik neydi?
`grid_research` maker modeli dolumu **limit fiyatında, aleyhe hareket olmadan**
varsayıyordu. Oysa araştırma tam tersini söylüyor: dolum, fiyat aleyhe gittiği
için gerçekleşir.

## Eklenen (`ui/adverse_selection.py`, 4 test geçti)
1. `fill_probability(near, opp)` — OLS katsayıları (R²=0,946)
2. `negative_drift(fills)` — dolum başına -0,8 bp
3. `maker_edge(p)` — rebate − drift; tipik maker edge **negatif** (-0,27 bp)
4. `corrected_grid_net()` — mevcut NET'i drift ile düzeltir

## Gerçek veriye etkisi
| Ölçüm | Önce | Sonra |
|---|---|---|
| Grid NET (54 işlem) | -%0,216 | **-%0,648** |
| Tek maker emin edge'i | varsayılan pozitif | **-0,27 bp** |

Bu, NO-GO kararını **üçüncü bağımsız yöntemle** (HAC+PBO+Holm'den sonra)
daha da güçlendirir. Canlı kapalı, brüt kâr iddiası yok.
