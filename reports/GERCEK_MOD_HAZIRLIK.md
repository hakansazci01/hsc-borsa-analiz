# GERÇEK PARA MODU — HAZIRLIK ANALİZİ

Bu belge gerçek para modunu AÇMAZ. Yalnızca hangi koşulların
eksik olduğunu gösterir. Şu an karar: **NO-GO**.

## Koşullar

- TAMAM — Gerçek emir kilitleri kapalı: kağıt üstü mod açık
- TAMAM — Kapı kararı NO-GO: NO-GO
- TAMAM — Yerel arm açık değil: emir yetkisi yok
- EKSİK — Maliyet sonrası kanıt var: edge verdict GO değil; verdict kendi failed_criteria listesiyle çelişiyor; paper-forward kanıtı GO değil; insan denetimi onaylı değil; DSR 0.001 < 0.95 eşiği; P
- TAMAM — Maliyet modeli geçerli: gidiş-dönüş %0.600
- TAMAM — Vergi/finansman alanları modelde: yapılandırmada yoksa sıfır kabul edilir

Durum: **5/6** koşul tamam; hazır mı: **hayır**.

## Gerçek moda geçmek için gerekenler (özet)

1. Yeterli sayıda işlemden sonra komisyon ve kayma düşülmüş net kâr pozitif olmalı.
2. Aynı sonuç farklı zamanlarda tekrarlanmalı; tek seferlik şans kabul edilmez.
3. Maksimum kayıp ve günlük zarar sınırları aşılmamalı.
4. Maliyet dökümü (komisyon, fark, kayma, vergi, finansman) güncel olmalı.
5. Kullanıcı açıkça onay vermeli; bu analiz onay yerine geçmez.

Bu koşullar sağlanmadan gerçek emir açmak, küçük sermayeyi komisyonlara kaybettirir.

