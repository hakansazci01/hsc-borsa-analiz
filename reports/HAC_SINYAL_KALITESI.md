# HAC / NEWEY-WEST SİNYAL KALİTESİ — internet araştırmasıyla güçlendirme

## Neden?
Mevcut `signal_quality.expectancy_ci` naive iid t-test kullanıyordu. Uzman kaynaklar
(ML4T Diagnostic, QuantJourney, FreshQuants, Hansen-Hodrick 1980) uyarıyor:
**örtüşen forward return'ler IC serisini otokorele yapar, naive t-stat anlamlılığı
şişirir.** Bu yüzden sinyal "var" sanılabilir.

## Eklenenler (`ui/signal_quality_hac.py`, 6 test geçti)
1. **Newey-West HAC** standart hata (Bartlett, lag = horizon−1)
2. **ICIR** = mean(IC)/std(IC), √12 yıllıklandırma açıklayıcı olarak işaretli
3. **Blok bootstrap** %95 CI (blok = horizon, otokorelasyon korunur)
4. **Holm** çoklu-test düzeltmesi (aile-wise FWER)
5. **Rolling IC** kararlılığı (tek rejim tuzağı uyarısı)

## Gerçek BTC_TRY ölçümü (4h, 500 bar, 5-bar forward)
| Ölçüm | Değer |
|---|---|
| Ortalama IC | 0,000623 |
| HAC t | 1,9413 |
| HAC p | **0,0522** |
| Bootstrap %95 CI | [-0,000095, +0,001217] → sıfırı içeriyor |
| ICIR | 0,042 (çok zayıf) |

## Sonuç
HAC p 0,05'in **biraz üstünde**, bootstrap CI sıfırı içeriyor, ICIR ~0,04.
Yani **sinyal kalitesi kanıtı yok** — NO-GO kararını bir kez daha doğruluyor.
Bu, "sahte sinyal" tuzağını kapatan gerçek bir geliştirmedir; kâr iddiası değil.

Sinyal kalitesi sayfasına HAC paneli eklendi. Canlı kapalı, brüt kâr yok.
