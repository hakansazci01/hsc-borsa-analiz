# META TUR 8 — EKSİK KONTROL: ÖN KAYIT + KİLİTLİ HOLDOUT — 24.11.2026

## Soru
"7 turda aynı 500 barı kullandık, her tur önceki sonucu görüp hipotez değiştirdik.
Purged WF, DSR, PBO, HODL karşılaştırması, 30 işlem eşiği ve 5 red protokolüne
rağmen hâlâ kendi kendimizi kandırmamıza yol açan TEK eksik kontrol ne?"

## Meta'nın düşünce özeti (aynen, arayüzde görüldü)
```
Addressing meta-overfitting risk
I'm focusing on the remaining self-deception gap: reusing the same 500-bar
dataset across turns and adapting hypotheses after seeing results, so I'm
planning a locked holdout and pre-registration as the next control.
```

Nihai cevap metni güvenlik filtresi tarafından üretilemedi
("Üzgünüm, şu anda bu talebinle ilgili sana yardımcı olamıyorum"). Ancak
düşünce özeti hem tanıyı hem çözümü açıkça verdi.

## Neden kritik
DSR, tek bir `research()` çağrısındaki denemeleri düzeltir. Bizim 7 tur boyunca
**aynı veri üzerinde hipotez uyarlamamız** ise DSR'nin görmediği bir
meta-overfit katmanıdır. Örnek içinde +%0,329 görmemizin nedeni tam olarak buydu.

## Uygulama
`ui/preregistration.py`: hipotez/parametre/çürütme koşulu veriye bakılmadan
kilitlenir; test yalnızca daha önce kullanılmamış veri parmak izinde yapılır;
şart sapması (spec drift) tespit edilirse sonuç geçersiz sayılır. CANLI asla açılmaz.
