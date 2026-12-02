# PURGED WALK-FORWARD + HOLDOUT DOĞRULAMA

Parametreler yalnızca eğitim bölümünde seçildi; embargo ile aray açıldı; kazanan parametre dokunulmamış holdout'ta ölçüldü. Gerçek emir YOK.

| Seri | Parametre | Eğitim net % | Holdout net % | İşlem | DSR | PBO | Geçti |
|---|---|---|---|---|---|---|---|
| BTCUSDT 1h | λ=3.0 trail=3.0 | 10.447637 | -4.67823 | 6 | 0.204 | 0.143 | False |
| ETHUSDT 4h | λ=3.0 trail=2.0 | 24.522954 | 5.258249 | 36 | 0.893 | 0.314 | False |
| BNBUSDT 1h | λ=3.0 trail=3.0 | 8.539357 | -5.527768 | 6 | 0.05 | 0.643 | False |
| BNBUSDT 4h | λ=2.0 trail=1.5 | 24.852635 | 0.977304 | 49 | 0.789 | 0.271 | False |

**Yorum:** Eğitimdeki +%10–25'lik sonuçların çoğu holdout'ta kayboldu veya negatife döndü — bu, aşırı uyumun klasik işareti. En iyi aday (ETH 4s) holdout'ta pozitif kalsa da DSR 0,95 eşiğinin ve PBO 0,1 sınırının altında kaldı. Dolayısıyla hiçbir aday gerçek emir için doğrulanmadı.

Karar: **NO-GO** — gerçek emir kapalı, `live_allowed=false`.

