# P0-77 Hacim filtresi hipotezi (5.1)

- **Durum (2026-12-17 ölçüm turu):** gerçek veriyle ölçüldü → **doğrulanmadı** (DSR>=0.95 ve PBO<=0.10 geçilmedi).
  Önceki durum "veri yok" idi; bu turda gerçek veri çekildi: Binance TR public klines
  (`api.binance.me`, 4h, 6 sembol: BTCTRY, ETHTRY, BNBTRY, SOLTRY, XRPTRY, AVAXTRY; her biri 10.000 bar,
  2022-05-25 → 2026-12-17). Veri `users/kline/*_4h.csv` altında (git dışı). Uydurma veri yok.
- **Kural:** son N mum ortalama hacmi eşik altındaysa giriş yok. N (5/10/20) ve eşik (eğitim dilimindeki
  ortalama hacim çeyreklikleri q=0/0,25/0,5/0,75) yalnız eğitimde seçilir, OOS'ta sabit tutulur.
  12 fold, purge 30, embargo 3, maker/taker ayrı; giriş kapanış i, çıkış kapanış i+1.
- **Eşik:** DSR>=0.95 ve PBO<=0.10 geçilmeden "doğrulandı" denmez; yayın yok, emir yok.
  DSR/PBO: `scripts/p0_69_strateji_ailesi.py` (`dsr_hesapla` → `ui/edge_senkron.deflated_sharpe`,
  `pbo_hesapla` → `ui/edge_senkron.cscv_pbo`).
- **Sonuç (taker 0,15 / maker 0,10 puan):**

| ölçüm | işlem | net ort. (puan) | PF | DSR | PBO | doğrulandı |
|---|---|---|---|---|---|---|
| BTCTRY taker | 1748 | -0,157 | 0,67 | ~0,000 | 0,250 | hayır |
| ETHTRY taker | 1409 | -0,139 | 0,77 | ~0,000 | 0,512 | hayır |
| BNBTRY taker | 2080 | -0,135 | 0,73 | ~0,000 | 0,369 | hayır |
| SOLTRY taker | 1370 | -0,032 | 0,96 | 0,015 | 0,063 | hayır |
| XRPTRY taker | 1416 | -0,138 | 0,81 | ~0,000 | 0,742 | hayır |
| AVAXTRY taker | 1450 | -0,082 | 0,90 | 0,001 | 0,190 | hayır |
| HAVUZ taker (6 sembol, N=72) | 9473 | -0,117 | — | 0,000 | 0,218 | hayır |
| HAVUZ maker (6 sembol, N=72) | 9473 | -0,067 | — | ~0,000 | 0,222 | hayır |

  En iyi tekil sonuç SOLTRY maker: DSR 0,083, PBO 0,060 (DSR eşiği geçmedi). Hiçbir sembol/HAVUZ eşiği geçmedi.
- **Betik:** `scripts/p0_77_hacim_filtresi.py` (`veri_getir` → gerçek CSV/çekim, `gercek_olcum()` → walk-forward
  DSR/PBO; veri yoksa hâlâ "veri yok"). Test: `tests/test_p0_77_hacim.py` 3 passed.
