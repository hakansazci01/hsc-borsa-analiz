# SERMAYE ROTASYONU SENARYOSU — GERÇEK VERİ ÖLÇÜMÜ

Kullanıcı senaryosu: gerçek Binance TR bakiyesi (TRY/BNB) boş durmasın;
yükselme olasılığı yüksek coine, hepsini bir yere koymadan parçalı
geçiş yapılsın; risk dağılsın.

## Gerçek başlangıç bilançosu
- BNB `0,02336168` → **₺855,29** (gerçek fiyat)
- TRY `24,408` → **₺24,41**
- **Toplam: ₺879,70**

## Ölçüm yöntemi (ileriye bakış yok)
- 5 coin için **1.600 gerçek saatlik mum** (Binance açık API).
- 400 barlık pencereyle olasılık hesaplanıyor; yalnızca o ana kadar
  olan veri kullanılıyor.
- Her 24 barda en yüksek olasılıklı 3 coine eşit parça (%25'er pay).
- **Her geçişte %0,5 maliyet bir kez düşülüyor.**
- Karşılaştırma: ilk varlığı (BNB) aynı dönemde tutmak (HODL).

## Gerçek sonuç
| Strateji | Net |
|---|---|
| Parçalı olasılık rotasyonu | **-%39,12** |
| BNB tutmak (HODL) | **-%14,87** |
| **Fark** | **rotasyon 24,25 puan daha kötü** |
| Geçiş sayısı | 99 |

Rotasyon, maliyet ve "yanlış tarafa geçiş" nedeniyle basit tutuşu
**24 puan** geride bıraktı. Senaryo mantıklı görünse de **gerçek veride
çalışmıyor**.

## Karar
Bu sonuçla rotasyon senaryosu **uygulanmadı**. Plan aracı (gerçek bakiye
+ gerçek olasılıkla öneri üretir) kullanıcıya açık kalmaya devam eder;
ancak otomatik sermaye kaydırması yoktur. Gerçek emir kapısı
`PAPER-ONLY`, karar **NO-GO**, hiçbir emir gönderilmedi.
