# ÇOKLU-COİN STRATEJİ TESTİ (14.12.2026)

Kaynak veri: Kaggle `franoisgeorgesjulien/crypto` (Binance 1h OHLCV, ~2,8 yıl),
4 saatliğe çevrildi. Her coin için 506 TL başlangıç, komisyon modeli dahil
(`ui/strategy_comparison.py`). **Emir kapısı NO-GO; bu test onu değiştirmez.**

## Sonuçlar (net TL, 4h)

| Coin | HODL | DCA | GRID | TREND | MM | BOLL |
|---|---:|---:|---:|---:|---:|---:|
| BTCUSDT | +2.832 | +1.028 | +446 | +2.133 | −456 | −1.545 |
| ETHUSDT | +2.066 | +1.855 | +985 | +4.857 | −455 | −1.649 |
| SOLUSDT | +3.808 | +726 | +1.013 | +471 | −455 | −929 |
| BNBUSDT | +62.355 | +8.869 | +412 | +52.968 | −457 | −1.429 |
| ADAUSDT | −22 | +442 | +718 | +2.430 | −455 | −1.445 |
| AVAXUSDT | +425 | −155 | +241 | +4.589 | +212 | −965 |
| LINKUSDT | +6.913 | +820 | +14.425 | +3.001 | −456 | −989 |
| DOTUSDT | +87 | −300 | +321 | −547 | −455 | −906 |
| ATOMUSDT | +293 | −60 | +1.886 | −245 | −455 | +1.898 |

## Özet (9 coin)

| Strateji | Ortalama | Medyan | Pozitif | HODL'u geçen |
|---|---:|---:|---:|---:|
| HODL | +8.751 | +2.066 | 8/9 | — |
| TREND | +7.740 | +2.430 | 7/9 | 3/9 |
| GRID | +2.272 | +718 | **9/9** | 4/9 |
| DCA | +1.469 | +726 | 6/9 | 1/9 |
| MM | −382 | −455 | 1/9 | 0/9 |
| BOLL | −884 | −989 | 1/9 | 1/9 |

## Yorum ve kararlar
- **GRID en tutarlı strateji:** 9/9 coin pozitif. Ortalaması HODL'un altında
  ama hiçbir coin'de kaybetmiyor; sermaye koruması için değerli.
- **TREND güçlü ama kırılgan:** 7/9 pozitif; DOT ve ATOM'da kaybediyor.
  Rejim filtresi olmadan tek başına kullanılmamalı.
- **MM ve BOLL bu haliyle kullanılmamalı** (1/9 pozitif). Parametre/davranış
  iyileştirilmeden kuyrukta "güvenilir strateji" sayılmaz.
- **HODL hâlâ en yüksek ortalama** (boğa dönemi + BNB uç örneği); medyanda
  TREND önde. Yani "piyasayı yenmek" değil, "tutarlılık" hedeflenmeli.
- Sonraki adım: GRID parametrelerini çoklu-coin üzerinde walk-forward ile
  doğrulamak; MM/BOLL'u ya düzeltmek ya devre dışı bırakmak.

## Walk-forward sonrası DÜZELTME (14.12.2026)

Her coin ilk %70 eğitim / son %30 test. Parametre eğitim ortalamasına göre
seçildi, görülmemiş dilimde ölçüldü.

| Strateji | En iyi parametre (eğitim) | Eğitim ort. | OOS ort. | OOS pozitif |
|---|---|---:|---:|---:|
| GRID | levels (0.01, 0.02, 0.03) | +2.528 | **−33** | 3/9 |
| BOLL | k=3.0 | −209 | **−151** | 0/9 |
| MM | spread %0,3 | −259 | **−243** | 0/9 |

**Düzeltme:** Önceki "GRID 9/9 pozitif" sonucu TÜM dönem üzerinde (in-sample)
ölçülmüştü; walk-forward'da GRID de dahil hiçbiri OOS'ta pozitif değil.
Bu yüzden bu üç strateji güvenilir kâr kaynağı olarak SUNULMAZ; motor
parametreleri bu sonuçlara göre DEĞİŞTİRİLMEDİ (kanıt yok).

Kural olarak benimsenmeli: bir strateji ancak **OOS pozitif + yılların en az
2/3'ünde pozitif** ise "aday" sayılır.

| TREND | (100, 50) | +11.017 | **−68** | 3/9 |

TREND de aynı desende: eğitimde çok güçlü (10.000 TL üzeri), OOS'ta negatif.
Sonuç: **hiçbir strateji ailesi bu veride OOS pozitif değil.** Bu, emir kapısının
NO-GO varsayılanını doğrular; yeni strateji eklemek yerine OOS dayanıklılığı
(gelişmiş rejim dağılımı, maliyet azaltma, istikrarlı parametre seçimi) üzerine
çalışılmalı.

## RSI(2) coklu-coin OOS sonucu (14.12.2026, 9 coin, 4h)

Cikis: basabas + izleyen 2ATR, 60 bar. Maliyet tur %0,30.
Eg itim: ilk %70 · OOS: son %30.

| Varyant | Eğitim ort/işlem | OOS ort/işlem | OOS pozitif coin | Pozitif yıl |
|---|---:|---:|---:|---:|
| RSI2 filtresiz | +%0,105 | **−%0,582** | 0/9 | 4/7 |
| RSI2 + SMA200 | +%0,655 | **−%0,678** | 0/9 | 4/7 |

Yıl toplamları (filtresiz): 2017 +299 · 2018 −640 · 2019 +45 · 2020 +569 ·
2021 +759 · 2022 −1281 · 2023 −440.

**Sonuç:** RSI2 de dahil hiçbir strateji OOS'ta pozitif değil. Rejim filtresi
eğitimde iyileştiriyor ama OOS'ta kurtarmıyor. Bu nedenle kâr motoru tarafında
"tamamdır" DENEMEZ; emir kapısı NO-GO doğru varsayılandır.

## GRID maliyet duyarlılığı (14.12.2026)

Aynı walk-forward bölümü, 9 coin, maliyet her dolumda tur başına:

| Maliyet | Eğitim ort. | OOS ort. | OOS pozitif |
|---:|---:|---:|---:|
| 20 bp | +2.790 TL | +89 TL | 4/9 |
| 30 bp | +2.724 TL | +59 TL | 4/9 |
| 40 bp | +2.659 TL | +28 TL | 4/9 |
| 60 bp | +2.528 TL | −33 TL | 3/9 |

Gerçek maker maliyetiyle (≈30 bp) bile GRID OOS ortalaması yalnız +59 TL ve
4/9 coin pozitif: bu **gürültü düzeyinde**, kanıtlanmış edge değil. Maliyet
düşüşü yönü doğru ama tek başına yeterli değil.

## Parametre kararliligi (15.12.2026)

Soru: bir yil en iyi olan parametre, SONRAKI yil da ise yariyor mu? (9 coin, 4h)

| Aile | Onceki yilin en iyisi sonraki yil pozitif | Not |
|---|---|---|
| GRID | 4/6 | 2022'de TUM parametreler ~-5.700 TL |
| TREND | 3/6 | 2022-2023'te TUM parametreler negatif |

Yillik toplamlar buyuk saliniyor (TREND 2021: +17.000 TL, 2022: -2.400 TL).
**Sonuc:** parametre performansi buyuk olcude piyasa rejimine bagli; gecmisin
"en iyi parametresi" guvenilir degil. Bu, statik parametre setleri yerine
rejim-farkinda dagitim (veya hic islem yapmama) gerektigini gosterir.

## TREND + SMA200 giris filtresi (15.12.2026)

| Varyant | Egitim ort. | OOS ort. | OOS pozitif | Pozitif yil |
|---|---:|---:|---:|---:|
| TREND (filtresiz) | +7.767 TL | **-140 TL** | 1/9 | 4/7 |
| TREND + SMA200 | +7.646 TL | **-98 TL** | 3/9 | 4/7 |

Filtre OOS'u biraz iyilestiriyor ama pozitife cevirmiyor; 2022-2023 hala negatif.
**Nihai arastirma sonucu:** uzun-yonlu, spot strateji ailelerinin hicbiri bu
veride OOS pozitif degil. Karli bir sistem icin farkli bir edge kaynagi
(kisa/hedge, vadeli-fonlama, maker rebate) veya disiplinli sekilde paper-only
kalmak gerekir. Emir kapisi NO-GO dogru varsayilandir.
