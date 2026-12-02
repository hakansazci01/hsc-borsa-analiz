# KARŞILAŞTIRMALI ARAŞTIRMA RAPORU — Meta 8. parti GÖREV3

Kaynak: `ui/meta_tasks_batch8.py::COMPARISON` (Meta yönlendirmesiyle 3 sistem)

| Sistem | İyi yaptığımız / güçlü yan | Kötü / eksik yan |
|---|---|---|
| Grid (biz) | Maliyet + purged WF + ön kayıt + kilitli holdout + 6 kapı + çoklu kontrol | **Edge yok**: 5/5 RED, HODL yenilemedi, en iyi net -%0,071 |
| Alım-satım sinyali (ML4T disiplini) | IC, purged CV, DSR/PBO disiplinini uyguluyoruz | Sinyal kalitesi ölçümü yeni; geçmiş örneklem az |
| Market making (AMM) | Maker fee + envanter skew modelleri var | 17/18 dolum aleyhe; kuyruk/adverse selection modeli zayıf |

## Sonuç
Başka sistemlerde de grid genelde HODL'u yenemiyor; fee + kayma temel katil,
aralık dışına çıkınca zarar büyüyor. Bizim eklediğimiz kontroller bu tuzakları
yakalıyor ve sistemi **NO-GO** tutuyor. Bu bir başarısızlık değil, dürüstlük kanıtı.

Canlı işlem kapalı. Brüt kâr yok. Sadece masraf sonrası net geçerli.
