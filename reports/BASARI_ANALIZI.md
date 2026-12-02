# İŞLEM AÇILSAYDI BAŞARI OLUR MUYDU?

Gerçek fiyatlar, eğitimde seçilen parametreler, dokunulmamış holdout. Maliyet artık **tur başına bir kez** (gidiş-dönüş %0,6) doğru uygulanıyor. Gerçek emir gönderilmedi.

| Seri | İşlem | Kazanma | Kâr faktörü | Net % | Bootstrap pozitif % | %5 persentil |
|---|---|---|---|---|---|---|
| ETHUSDT 4h λ2.0 T3.0 | 20 | 20.0% | 0.5204 | -18.1847 | 15.7% | -45.0925% |
| BNBUSDT 4h λ3.0 T3.0 | 9 | 33.3% | 1.1531 | 1.6368 | 56.7% | -12.2162% |

**Yorum:** En iyi adaylarda bile kazanma oranı düşük, kâr faktörü 1'in altında veya pozitif sonuç çok az işleme dayanıyor. Bootstrap tekrarlamalarında %5 persentil belirgin negatif — yani kötü senaryo ihtimali yüksek. Bu nedenle işlem açılsaydı tutarlı bir başarı beklenmezdi.

Karar: **NO-GO** — gerçek emir kapalı, `live_allowed=false`.

