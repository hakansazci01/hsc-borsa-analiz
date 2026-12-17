# P0-77 Hacim filtresi hipotezi (5.1)

- **Durum (2026-12-17 ölçüm turları):** gerçek veriyle ölçüldü → **hiçbir aralıkta doğrulanmadı** (DSR>=0.95 ve PBO<=0.10 geçilmedi).
  Önceki durum "veri yok" idi. Veri kaynakları: Binance TR public klines (`api.binance.me`, `scripts/p0_70_trend_dogrulama.py:48,66`)
  ve BIST için borsapy (`scripts/bist_strateji_karsilastirma.py:31-38`, `bp.Ticker(sym).history`). Hepsi gerçek borsa verisi; uydurma yok.
  Yerel kopyalar: `users/kline/*_{4h,1h,1d}.csv` (Binance TR, 6 sembol) ve `users/kline/bist/*_{1d,1h}.csv` (BIST, 10 sembol), git dışı.
- **Kural:** son N mum ortalama hacmi eşik altındaysa giriş yok. N (5/10/20) ve eşik (eğitim dilimindeki ortalama hacim
  çeyreklikleri q=0/0,25/0,5/0,75) yalnız eğitimde seçilir, OOS'ta sabit tutulur. 12 fold, purge 30, embargo 3, maker/taker ayrı;
  giriş kapanış i, çıkış kapanış i+1. DSR/PBO: `scripts/p0_69_strateji_ailesi.py` → `ui/edge_senkron.deflated_sharpe` / `cscv_pbo`.
- **Eşik:** DSR>=0.95 ve PBO<=0.10 geçilmeden "doğrulandı" denmez; yayın yok, emir yok.

## Sonuç özeti (HAVUZ)

| veri | aralık | bar/sembol | tur | işlem | net toplam (puan) | DSR (N=72) | PBO | doğrulandı |
|---|---|---|---|---|---|---|---|---|
| Binance TR 6 sembol (2022-05-25 → 2026-12-17) | 4h | 10.000 | taker | 9473 | -1109,68 | 0,000 | 0,218 | hayır |
| Binance TR 6 sembol | 4h | 10.000 | maker | 9473 | -636,03 | 0,000 | 0,222 | hayır |
| Binance TR 6 sembol (2025-10-26 → 2026-12-17) | 1h | 10.000 | taker | 8542 | -1342,39 | 0,000 | 0,393 | hayır |
| Binance TR 6 sembol | 1h | 10.000 | maker | 8542 | -915,29 | 0,000 | 0,429 | hayır |
| Binance TR 6 sembol (2019-12-20 → 2026-12-17) | 1d | 2009–2555 | taker | 1833 | +203,27 | 0,068 | 0,746 | hayır |
| Binance TR 6 sembol | 1d | 2009–2555 | maker | 1833 | +294,92 | 0,142 | 0,722 | hayır |
| BIST 10 sembol (2019-09-05 → 2026-12-16) | 1d | 1825 | taker | 3043 | -15,03 | 0,004 | 0,397 | hayır |
| BIST 10 sembol | 1d | 1825 | maker | 3043 | +137,12 | 0,043 | 0,373 | hayır |
| BIST 10 sembol (2025-09-19 → 2026-12-16) | 1h | 3102 | taker | 4630 | -542,18 | 0,000 | 0,393 | hayır |
| BIST 10 sembol | 1h | 3102 | maker | 4630 | -310,68 | 0,000 | 0,401 | hayır |

## En iyi tekil sonuçlar (eşiği geçen yok)

- 4h: SOLTRY maker DSR 0,083 / PBO 0,060 (taker DSR 0,015 / PBO 0,063).
- 1h: tüm semboller net negatif; en yüksek tekil DSR ≈0 (AVAXTRY maker 7,7e-11); PBO 0,131–0,722.
- 1d: BNBTRY maker DSR 0,396 / PBO 0,734; BNBTRY taker DSR 0,310 / PBO 0,758; en düşük PBO BTCTRY 0,310 (DSR 0,107).
- BIST 1d maker: SAHOL DSR 0,430 / PBO 0,635; GARAN DSR 0,227 / PBO 0,397; en düşük PBO THYAO 0,075 (DSR 0,060).
- BIST 1h maker: KCHOL DSR 0,047 / PBO 0,238; GARAN PBO 0,016 (DSR 0,003); en yüksek tekil DSR 0,047.
- Dolayısıyla DSR>=0.95 ve PBO<=0.10 şartını birlikte sağlayan sembol/havuz/aralık yok.

## Tekil sembol tabloları (değerler: net ort. puan · DSR · PBO)

- **Binance 4h taker:** BTCTRY -0,157 · 0,000 · 0,250 | ETHTRY -0,139 · 0,000 · 0,512 | BNBTRY -0,135 · 0,000 · 0,369 |
  SOLTRY -0,032 · 0,015 · 0,063 | XRPTRY -0,138 · 0,000 · 0,742 | AVAXTRY -0,082 · 0,001 · 0,190. (işlem 1748/1409/2080/1370/1416/1450)
- **Binance 4h maker:** BTCTRY -0,107 · 0,000 · 0,274 | ETHTRY -0,089 · 0,000 · 0,528 | BNBTRY -0,085 · 0,000 · 0,393 |
  SOLTRY +0,018 · 0,083 · 0,060 | XRPTRY -0,088 · 0,001 · 0,734 | AVAXTRY -0,032 · 0,014 · 0,183.
- **Binance 1h taker (işlem 1300–1555):** BTCTRY 0 · 0,131 | ETHTRY 0 · 0,171 | BNBTRY 0 · 0,143 | SOLTRY 0 · 0,651 |
  XRPTRY 0 · 0,722 | AVAXTRY 0 · 0,643; net ort. -0,145…-0,166.
- **Binance 1h maker:** net ort. -0,095…-0,116; DSR ≈0 tümü; PBO 0,131–0,722.
- **Binance 1d taker (işlem 219–357):** BTCTRY DSR 0,107 / PBO 0,310 (+0,092) | ETHTRY 0,222 / 0,381 (+0,199) |
  BNBTRY 0,310 / 0,758 (+0,279) | SOLTRY 0,082 / 0,325 (+0,091) | XRPTRY 0,042 / 0,663 (-0,022) | AVAXTRY 0,050 / 0,821 (+0,007).
- **Binance 1d maker (işlem 219–357):** BTCTRY 0,156 / 0,321 (+0,142) | ETHTRY 0,296 / 0,381 (+0,249) |
  BNBTRY 0,396 / 0,734 (+0,329) | SOLTRY 0,107 / 0,310 (+0,141) | XRPTRY 0,056 / 0,667 (+0,028) | AVAXTRY 0,067 / 0,821 (+0,057).
- **BIST 1d taker (işlem 230–415):** THYAO 0,030 / 0,075 | GARAN 0,155 / 0,377 | AKBNK 0,145 / 0,310 | ASELS 0,085 / 0,329 |
  SISE 0,006 / 0,313 | EREGL 0,031 / 0,429 | TUPRS 0,007 / 0,413 | KCHOL 0,002 / 0,774 | SAHOL 0,278 / 0,647 | BIMAS 0,126 / 0,639.
- **BIST 1d maker (işlem 230–415):** THYAO 0,060 / 0,075 | GARAN 0,227 / 0,397 | AKBNK 0,206 / 0,337 | ASELS 0,131 / 0,333 |
  SISE 0,015 / 0,333 | EREGL 0,055 / 0,385 | TUPRS 0,015 / 0,401 | KCHOL 0,006 / 0,798 | SAHOL 0,430 / 0,635 | BIMAS 0,201 / 0,627.
- **BIST 1h taker (işlem 306–547):** THYAO 0,000 / 0,234 | GARAN 0,000 / 0,032 | AKBNK 0,000 / 0,667 | ASELS 0,000 / 0,214 |
  SISE 0,000 / 0,520 | EREGL 0,000 / 0,413 | TUPRS 0,000 / 0,294 | KCHOL 0,002 / 0,266 | SAHOL 0,000 / 0,246 | BIMAS 0,000 / 0,730; net ort. -0,050…-0,146.
- **BIST 1h maker (işlem 306–547):** THYAO 0,014 / 0,325 | GARAN 0,003 / 0,016 | AKBNK 0,000 / 0,718 | ASELS 0,000 / 0,254 |
  SISE 0,000 / 0,627 | EREGL 0,000 / 0,567 | TUPRS 0,000 / 0,393 | KCHOL 0,047 / 0,238 | SAHOL 0,000 / 0,242 | BIMAS 0,000 / 0,746.

- **Betik:** `scripts/p0_77_hacim_filtresi.py` (`--aralik 4h|1h|1d`, `--kaynak binance|bist`; veri yoksa hâlâ "veri yok").
  Test: `tests/test_p0_77_hacim.py` 3 passed.
