# "AL, KÂR GELİNCE SAT, BAŞKAYA GEÇ" TESTİ

Kullanıcının önerdiği kural gerçek BTC/ETH fiyatlarında simüle edildi.
Maliyet gidiş-dönüş %0,6, tur başına bir kez. Gerçek emir yok.

| Zaman | Kâr hedefi | İşlem | Kazanç | Net % |
|---|---|---|---|---|
| 1 saat | %0,9 | 32 | 14 | -16,61 |
| 1 saat | %1,8 | 28 | 8 | -16,00 |
| 1 saat | %3,0 | 27 | 8 | -11,56 |
| 4 saat | %0,9 | 211 | 108 | -156,77 |
| 4 saat | %1,8 | 181 | 68 | -146,94 |
| 4 saat | %3,0 | 164 | 50 | -131,40 |

## Neden zarar?
Kural "kâr görünce satıyor" ama zararı da aynı hızda kesmiyor: 4 saatlik
senaryoda 181 işlemin 113'ü zararlı; ortalama zarar, ortalama kazancı
yutuyor. Üstüne her turda %0,6 maliyet var. Yani **kâr almak tek başına
strateji değil**; zarar durdurma, pozisyon boyutu ve maliyet eşiği şart.

Karar: **NO-GO** — gerçek emir kapalı, `live_allowed=false`.
