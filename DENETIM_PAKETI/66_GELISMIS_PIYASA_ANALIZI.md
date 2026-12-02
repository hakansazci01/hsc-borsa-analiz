# GELİŞMİŞ PİYASA ANALİZİ — internet araştırması + Meta onayı

## Kaynaklar
- Parkinson (1980): high-low volatilite estimator
- Venym Labs (2026): HMM K=2/3/4 BIC seçimi, causal forward filtering
- sortaquant: emergency hysteresis (0.70 giriş / 0.40 çıkış, 30 tick doğrulama)
- HALO / Quant Finance Collective (2026): poll cadence strateji parametresi
- BOCPD: ani değişim noktası tespiti

## Meta'nın değerlendirmesi
**Uygulanan 5:** Parkinson vol, hysteresis, poll cadence, HMM K seçimi, BOCPD.
**Reddedilen 3:** VPIN, markout t+100ms, 500ms feed watchdog — gerçek zamanlı
order-book / ms verisi gerekir; 15 dk gecikmeli ücretsiz veride çalışmaz.

> "EVET, modülü bağlayıp gerçek veride test et, çünkü hepsi paper/test, canlı
> kapalı, NO-GO korundu, değerler gerçekçi. ::ILERI"

## Gerçek BTC_TRY ölçümleri (4h, 500 bar)
| Ölçüm | Değer |
|---|---|
| Parkinson vol | 0,00899343 |
| Close-to-close vol | 0,008353 |
| HMM BIC K seçimi | K=2 (skor 94,71) |
| BOCPD alarm | olasılık 0,068 → alarm yok |
| Gerçekçi cadence | 15 dk (5 dk istek, veri gecikmesi altına inmez) |

## Kod ve kanıt
`ui/advanced_market.py` · `tests/test_advanced_market.py` (5 test) ·
ANA PANEL'de canlı gösterim · pytest **688 passed** · dogrula **14/14**.

Canlı işlem kapalı, NO-GO onaylı. Bu özellikler analiz derinliğini artırır,
kâr iddiası üretmez.
