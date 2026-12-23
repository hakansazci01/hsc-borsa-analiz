# BIST ölçüm turu (2026-12-23)

Salt ölçüm: emir yok, parametre yayını yok, gerçek para kilidi açılmadı.
Veri: gerçek BIST günlük mumlar (borsapy canlı çekim + `users/kline/bist/*_1d_max.csv`).
Kanıt dosyaları: `reports/bist_strateji_karsilastirma_2026_12_23.md`,
`reports/bist_karsilastirma_oos20.md`, `reports/bist_karsilastirma_oos40.md`.

## Yöntem

- `scripts/bist_strateji_karsilastirma.py`: hisse başına ilk %(1-OOS) eğitim,
  son OOS oranı **görülmemiş** veri; maliyet sonrası NET TL.
- Maliyet modeli: tek yön komisyon varsayılanı %0,10 (`ui/fee_sensitivity`),
  ayrıca %0,05 / %0,20 duyarlılık taraması yapıldı.
- Stratejiler: HODL, DCA, GRID, TREND, MM, BOLL (`ui/strategy_comparison.py`).

## Sonuç 1 — OOS oranına göre dayanıklılık

| Strateji | OOS %20 (15 hisse) | OOS %30 (10 hisse) | OOS %40 (15 hisse) |
|---|---|---|---|
| **BOLL** | +70,2 · 11/15 pozitif | +88,9 · 9/10 | +122,4 · 13/15 |
| **GRID** | +27,7 · 9/15 | +202,7 · 10/10 | +27,8 · 13/15 |
| HODL | +73,7 · 8/15 | +395,2 · 8/10 | +370,7 · 12/15 |
| DCA | -41,7 · 5/15 | +111,7 · 6/10 | +72,9 · 7/15 |
| TREND | -12,7 · 4/15 | +88,8 · 3/10 | -7,1 · 3/15 |
| **MM** | -100,4 · **0/15** | -132,4 · **0/10** | -181,8 · **0/15** |

- **BOLL** üç OOS oranında da pozitif ve en tutarlı aktif strateji.
- **GRID** pozitif ama ortalama getirisi oynak; dolum varsayımı iyimser
  (`ui/grid_attribution.py:60-63` açıkça uyarıyor).
- **MM** her dilimde ve 40 hisse-koşusunun tamamında negatif → kullanılmamalı.
- **TREND** maliyete ve dilime duyarlı → yön veremez.
- HODL yüksek getirisi büyük ölçüde **beta** (ASELS OOS +2558 tek başına ortalamayı taşıyor).

## Sonuç 2 — maliyet duyarlılığı (10 hisse, OOS %30, yerel mumlar)

| Komisyon (tek yön) | HODL | BOLL | TREND |
|---|---|---|---|
| %0,05 | +3446 · 10/10 | +325 · **10/10** | +462 · 7/10 |
| %0,10 | +3446 · 10/10 | +308 · **10/10** | +436 · 6/10 |
| %0,20 | +3445 · 10/10 | +273 · **10/10** | +384 · 5/10 |

GRID round-trip maliyet taraması: 40 bp → +25,8 (10/10) · 60 bp → +20,8 (10/10) ·
80 bp → +15,7 (10/10) · 100 bp → +10,7 (7/10).

- **BOLL maliyete dayanıklı**: komisyon 4 katına çıkınca bile pozitif ve 10/10.
- **TREND maliyete kırılgan** (7/10 → 5/10) → gerçek maliyetle yön veremez.
- **GRID** 100 bp'ye kadar pozitif ama dolum gerçekçiliği kanıtlanmadı.

## Sonuç 3 — 12-fold walk-forward + DSR/PBO (10 hisse, 1d, maliyet %0,4/tur)

Fold: 12 · purge 10 · embargo 2 · eşikler DSR ≥ 0,95 ve PBO ≤ 0,10 (`ui.edge_senkron`).

| Aile | Aday sayısı | OOS işlem | OOS ortalama | DSR | PBO | Karar |
|---|---|---|---|---|---|---|
| BOLL (p20/50 × k1,5/2/2,5 × çıkış × tutma) | 24 | 114 | +%1,65 | **0,487** | **0,417** | geçmedi (iki eşik de) |
| GRID (4 seviye seti, 60 bp) | 4 | 12.120 bar | +3753 TL | **0,948** | **0,012** | sınırda: DSR eşiğin altında |

- BOLL'un OOS getirisi pozitif olsa da seçim yanlılığı düzeltildiğinde DSR 0,49 ve
  PBO 0,42 → **doğrulanmadı**. OOS'ta en sık seçilen ayar p50/k2,5/üst bant/30 bar.
- GRID PBO'yu rahat geçiyor, DSR 0,948 ile eşiğin hemen altında; ayrıca dolum
  varsayımı iyimser ve yalnız 4 aday test edildi (N düşük → DSR daha az cezalı).
  **Geçti sayılmaz.**

### Genişletilmiş tekrar (aynı gün, aynı yöntem)

BOLL, iki zaman dilimi × üç maliyet (10 hisse):

| tf | maliyet | n | ort. | DSR | PBO |
|---|---|---|---|---|---|
| 1d | %0,2 | 114 | +%1,85 | 0,573 | 0,441 |
| 1d | %0,4 | 114 | +%1,65 | 0,487 | 0,417 |
| 1d | %0,6 | 114 | +%1,45 | 0,400 | 0,377 |
| 4h | %0,2 | 154 | +%1,03 | 0,666 | **0,020** |
| 4h | %0,4 | 154 | +%0,83 | 0,495 | **0,016** |
| 4h | %0,6 | 154 | +%0,63 | 0,319 | **0,012** |

- 4h'de PBO mükemmel ama **DSR hiçbir maliyette 0,95'e ulaşmıyor** (en iyi 0,666).
  Seçilen ayar her koşuda aynı (p50/k2,5/üst bant/30 bar) → PBO düşük çıkması beklenen
  sonuç; edge'in kendisi hâlâ kanıtsız.

GRID, **9 adaya** çıkarıldığında (1d, 60 bp): DSR **0,899**, PBO 0,0; 80 bp: DSR 0,698.
Önceki 0,948 yalnız 4 adaydan geliyordu → aday sayısı dürüstçe artınca **DSR eşiği
kayboldu**. Kuyruk dolum düzeltmesi (`ui/queue_fill_model.py`) yalnız daha da düşürür
(dolum < 1 ve aleyhe seçim). GRID de **doğrulanmadı**.

## Sonuç 4 — AL / BEKLE / SAT istatistikleri (10 hisse, ufuk 10 bar, maliyet %0,4)

Yöntem: her koşul yalnız **yeni oluştuğu** barda, çakışmayan pencerelerle sayıldı;
%70 eğitim / %30 OOS. Karar kuralı: OOS t ≥ 2 ve ortalama > 0 → AL; t ≤ -2 → SAT;
aksi halde BEKLE.

**Kritik taban:** 1d OOS'te koşulsuz 10-bar getiri **+1,52% (t=5,9, 10/10 hisse pozitif)**.
Yani ölçülen dönemde "al ve tut" başlı başına güçlüydü; sinyallerin çoğu bunun üstüne
küçük bir katkı.

| Koşul (1d) | IS ort. | OOS n | OOS ort. | kazanma | OOS t | Karar |
|---|---|---|---|---|---|---|
| BB alt bant + rejim | +1,40 | 112 | +2,44 | %58 | +3,33 | AL |
| BB alt bant (rejimsiz) | +0,95 | 182 | +2,43 | %61 | +4,40 | AL |
| RSI2<10 (rejimsiz) | +0,78 | 469 | +2,18 | %60 | +5,63 | AL |
| RSI2<10 + rejim | +0,72 | 328 | +2,03 | %60 | +4,25 | AL |
| pullback EMA50 + rejim | +0,61 | 281 | +1,14 | %51 | +2,43 | AL |
| rejim üstü | +0,11 | 124 | +0,92 | %52 | +1,42 | BEKLE |
| hacim + pullback20 | +0,59 | 360 | +0,91 | %51 | +1,99 | BEKLE |
| SAT? BB üst bant | +0,62 | 293 | +0,68 | %54 | +1,25 | BEKLE |
| SAT? RSI2>90 | +0,73 | 522 | +0,58 | %50 | +1,56 | BEKLE |

- Tabana göre fazla getiri: RSI2<10 → +0,66 puan (8/10 hissede tabanı geçti);
  BB alt bant → +0,91 puan (6/10 hissede geçti, ASELS/TUPRS daha kötü).
- **4h'de hiçbir koşul anlamlı değil** (hepsi t < 2); taban da ~0.
- **SAT sinyali kanıtlanmadı:** "sat" koşullarından sonra bile ileri getiri pozitif
  (boğa dönemi). Sinyalle satmak için istatistik yok.

**Yön veren karar:**
- **AL:** yalnız günlük dilimde, dip koşulunda (RSI2<10 veya BB alt bant) ve küçük
  pozisyonla; üstünlük tabana göre ~0,7-0,9 puan ve çoklu test düzeltmesine dayanmıyor.
- **BEKLE:** 4h tüm koşullar; trend aşağıdayken; sinyal yokken. Zamanlama kanıtı yok.
- **SAT:** sinyal tabanlı çıkış yok. Savunulabilir tek çıkış **risk yönetimi**: ATR stop
  + zaman aşımı (izleyen stop ölçüldü: zararın kaynağı).

## Sonuç 5 — 30 hisseye genişletilmiş ölçüm (aynı gün)

Evren 10 → **30 hisse** (borsapy gerçek günlük veri, `users/kline/bist/*_1d_max.csv`).
Taban OOS 10-bar getiri: **+%1,27 (t=7,3)** → dönem güçlü boğa.

| Koşul | n | OOS ort. | kazanma | t | DSR (N=10) | Etiket |
|---|---|---|---|---|---|---|
| AL: BB alt bant | 530 | +2,05 | %59 | +5,48 | 1,000 | AL |
| AL: BB alt + rejim | 273 | +1,87 | %55 | +3,50 | 0,967 | AL |
| AL: RSI2<10 | 1364 | +1,22 | %55 | +4,92 | 1,000 | AL |
| AL: RSI2<10 + rejim | 871 | +1,11 | %55 | +3,38 | 0,964 | AL |
| AL: hacim + pullback20 | 1251 | +0,83 | %50 | +3,14 | 0,945 | AL |
| AL: pullback50 + rejim | 792 | +0,41 | %50 | +1,32 | 0,398 | BEKLE |
| SAT?: BB üst bant | 829 | +1,38 | %55 | +3,85 | 0,991 | (sat için ters) |
| SAT?: RSI2>90 | 1507 | +1,02 | %52 | +3,77 | 0,992 | (sat için ters) |

**Kritik yorum:** DSR yüksekliği "tabanı geçti" demek DEĞİL; DSR yalnız Sharpe > 0'ı test eder.
RSI2<10 ortalaması (+1,22) tabanın (+1,27) **altında**. Yalnız BB alt bant (+2,05) tabanı anlamlı biçimde aşıyor.
"SAT" koşullarından sonra da getiri pozitif → **sat sinyali yok**.

Yıl tutarlılığı (OOS ortalaması): RSI2<10 → 2022 +4,6 · 2023 +2,4 · 2024 +1,3 · 2025 +1,4 ·
**2026 -0,9**; BB alt bant → 2022 +4,2 · 2023 +3,0 · 2024 +2,5 · 2025 +2,8 · **2026 +0,1**.
Yani son yıl avantaj fiilen sıfırlandı.

Kural portföyü `(RSI2<10 veya BB alt) & c>EMA200` → giriş; 10 bar veya 3×ATR stop → çıkış
(30 hisse, OOS %30): medyan getiri **+%28,2** (ort. +%33,8), medyan maksDD **-%32,0**;
**HODL'u geçen yalnız 3/30**; HODL medyan **+%338,9**. Zamanlama kuralı bu dönemde al-tutun çok gerisinde.

## Dürüst sınırlar (yön vermeden önce kapanmalı)

1. **Hayatta kalma yanlılığı**: evren bugün var olan büyük hisseler; delist olanlar yok.
2. **Tek dönem**: OOS dilimleri 2024-2026 ağırlıklı boğa dönemi; tüm strateji ve HODL pozitif.
3. **Dolum/kuyruk**: GRID/MM dolum varsayımı gerçek order book ile doğrulanmadı.
4. **Maliyet varsayımı**: BIST güncel resmî tarife bu oturumda internetten doğrulanamadı
   (web arama sağlayıcısı çalışmıyor: HTTP 402); %0,05-0,20 aralığı senaryo olarak test edildi.
5. BOLL bile HODL'u yalnız 4-10/15 hissede geçiyor → **alpha değil**, düşük maruziyetli pozitif.

## Yön (önerilen sıra)

1. ~~BOLL ve GRID'i 12-fold walk-forward + DSR/PBO ile ölç~~ → yapıldı (Sonuç 3):
   ikisi de eşiği birlikte geçmedi; GRID DSR'de sınırda.
2. Delist/endeks dışı hisse geçmişi ekleyip evreni hayatta kalma yanlılığından arındır.
3. GRID için gerçek kuyruk dolum modeli (`ui/queue_fill_model.py`) bağla.
4. Ancak bu üçü yeşil olursa BIST'i canlı değerlendirmeye taşı.

**Karar: NO-GO.** Bu belge yön verir, emir yetkisi vermez.
