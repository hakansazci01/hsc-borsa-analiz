# P0-64 — giriş kapısı + izleyen stop dönem dayanıklılığı

Tarih: 2026-12-16 · Betik: `scripts/p0_64_donem_dayaniklilik.py` · Test: `tests/test_p0_64_donem_dayaniklilik.py` (4 passed)

Amaç: düzeltmenin (izleyen stop) katkısı tek OOS dilimine bağlı mı? Veri Binance TR 4h;
BTC_TRY ve ETH_TRY 6000 bar, üçer dönem dilimine (erken/orta/son) bölündü; her dilimde 4 fold,
taker tur maliyeti 0,60 puan. İzleyen stop mevcut kod, "sabit ilk stop" düzeltme öncesi taban.

Not: P0-56/P0-57 kod referansları repoda bulunamadı; ölçüm mevcut giriş sinyali ve çıkış kuralı üzerinden yapıldı.

## Sonuçlar

| Sembol | Dilim | Tip | İşlem | OOS PF | Net ort. | Ücret payı |
|---|---|---|---|---|---|---|
| BTCTRY | erken | izleyen | 3 | 0,0000 | -2,6376 | 0,1853 |
| BTCTRY | erken | sabit | 3 | 0,0000 | -3,1414 | 0,1604 |
| BTCTRY | orta | izleyen | 3 | 0,7234 | -0,4509 | 0,5710 |
| BTCTRY | orta | sabit | 3 | 0,0000 | -2,9652 | 0,1683 |
| BTCTRY | son | izleyen | 3 | 2,9758 | +1,9068 | 0,2393 |
| BTCTRY | son | sabit | 3 | 3,2474 | +2,1689 | 0,2167 |
| ETH_TRY | erken | izleyen | 4 | 3,3655 | +5,2593 | 0,1024 |
| ETH_TRY | erken | sabit | 4 | 2,6825 | +5,0897 | 0,1055 |
| ETH_TRY | orta | izleyen | 3 | yok | +4,9966 | 0,1072 |
| ETH_TRY | orta | sabit | 3 | 16,6696 | +21,9484 | 0,0266 |
| ETH_TRY | son | izleyen | 4 | 0,1047 | -3,3783 | 0,1508 |
| ETH_TRY | son | sabit | 4 | 0,2076 | -2,9903 | 0,1671 |

## Karar

- İzleyen stop katkısı **tutarlı değil**: BTC orta ve ETH erken'de daha iyi; BTC son, ETH orta ve ETH son'da daha kötü.
- 3 işlemli dilimlerde PF aşırı oynak; sonuç istatistiksel olarak zayıf.
- Hiçbir dilimde kanıt "düzeltme her dönemde iyileştiriyor" demiyor. Yayın yok, parametre değişmedi.
