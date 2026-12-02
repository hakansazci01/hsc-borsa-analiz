# DURAKLAT ne demek?

Sistem şu an yeni işlem açmıyor. Bu bir hata değil, **güvenli durumdur**.

## Neden?
Net kâr maliyetleri karşılamıyor veya veri gecikmeli/yok.

## Ne yapmalısın?
Hiçbir şey. Canlı işlem zaten kapalı. Sistem düzelince kendiliğinden DEVAM'a
geçmez; yalnızca yetkili reset ile açılır.

## Kâr mı?
Sadece **masraf düşülmüş net kâr** gösterilir. Resmi Binance ücretiyle düzeltildi:
net **-%0,216** (BNB indirimli senaryoda -%0,166), aynı dönem HODL **-%18,16**.
Şu an **NO-GO** — canlı işlem kapalı.

## Araştırma özeti (internet kaynaklı)
HAC (Newey-West), PBO/CSCV ve Holm çoklu-test düzeltmesi üçü birden **NO-GO** diyor.
Gerçek BTC_TRY verisinde HAC p=0,052, bootstrap CI sıfırı içeriyor, ICIR 0,042.
Yani sinyal edge'i yok — canlı işlem açılmıyor. Kaynak: `reports/ARASTIRMA_OZET_NO_GO.md`.

## Adverse selection
Maker emirler fiyat aleyhe hareket ettiğinde dolar. Araştırmada dolum başına
~-0,8 bp negative drift ölçüldü (Binance BTC perpetual canlı deneyi, 232.897 emir).
Bu yüzden görünen maker kârı gerçekte negatiftir (-0,27 bp).

_(Kaynak: ui/meta_tasks_batch7.py::USER_GUIDE; araştırma ekleri: reports/HAC_SINYAL_KALITESI.md, reports/ADVERSE_SELECTION_ARASTIRMA.md)_
