# ARAŞTIRMA ÖZETİ — HAC + PBO + HOLM ÜÇÜ BİRDEN NO-GO

İnternet kaynakları: ML4T Diagnostic (HAC IC, PBO/CSCV), Hansen-Hodrick 1980,
Holm 1979, QuantJourney sinyal kalitesi rehberi.

## Gerçek BTC_TRY ölçümleri (4h, 500 bar, 5-bar forward)
| Test | Sonuç |
|---|---|
| Newey-West HAC t / p | 1,94 / **0,052** (anlamlı değil) |
| Blok bootstrap %95 CI | sıfırı içeriyor |
| ICIR | 0,042 (çok zayıf) |
| PBO (CSCV) | 0,333 ≥ 0,10 → **NO-GO** |
| Holm çoklu-test düzeltmesi | hiçbir sinyal anlamlı değil → **NO-GO** |
| Hansen-Hodrick etkin örneklem | 490 IC → **98** bağımsız (÷5), t düzeltmesi √5=2,24 |

## Karar
Üç bağımsız istatistiksel denetim (HAC, PBO, Holm) **aynı anda NO-GO** diyor.
Bu, önceki NO-GO kararının yalnızca tekrarı değil; **farklı yöntemlerle doğrulanması**.

Kod: `ui/signal_quality_hac.py` (6 test), `ui/research_validation.py` (5 test).
Sinyal kalitesi sayfasına HAC paneli eklendi. Canlı kapalı, brüt kâr yok.
