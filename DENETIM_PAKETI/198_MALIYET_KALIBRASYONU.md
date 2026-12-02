# MALİYET KALİBRASYONU — "ÇOK MU KATIYIZ?"

Araştırma: ufak kâr hedefli botlar limit/maker emir kullanıp spread ve
kaymayı önler; komisyon gerçek hesapta %0,10 (modelimizde %0,15 varsayılmıştı).
Bu yüzden maliyet yapısını üç senaryoda ölçtük (gerçek BTC/ETH, 4000 bar).

| Maliyet modeli | Tur maliyeti | Etki |
|---|---|---|
| Mevcut muhafazakâr | %0,60 | az işlem, yüksek eşik |
| Gerçek komisyon + taker | %0,50 | daha fazla işlem ama çoğu net negatif |
| Gerçek komisyon + maker (limit) | %0,20 | en fazla işlem; ETH 1s meanrev +%5,45 |

## Bulgular
- **Evet, katılık kısmen maliyet varsayımından geliyor.** %0,6 yerine
  %0,2 maliyetle ETH 1 saatte 130 işlem ve +%5,45 net göründü.
- **Ama bu yeterli kanıt değil:** DSR 0,601 (eşik 0,95), PBO verisi
  yetersiz; diğer serilerde sonuçlar negatif kaldı.
- Maker modeli **iyimserdir**: limit emrin dolacağı garanti edilmez;
  dolmazsa fırsat kaçar, takip ederse kâr değişir.

## Sonuç
Kuralları keyifle gevşetmiyoruz: maliyeti gerçeğe yaklaştırdık, yeni
fırsatları gördük, ama istatistiksel eşik hâlâ geçilmedi. Bu yüzden
gerçek emir kapalı. Eğer DSR ≥ 0,95 ve PBO < 0,1 bir aday uzun veride
de net pozitif kalırsa, o zaman gerçek mod değerlendirilir.

Karar: **NO-GO** · `live_allowed=false`.
