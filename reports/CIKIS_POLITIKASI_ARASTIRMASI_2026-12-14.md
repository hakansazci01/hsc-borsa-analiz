# ÇIKIŞ POLİTİKASI ARAŞTIRMASI (14.12.2026)

Amaç: kâr merkezinin en büyük kayıp kaynağı olan "izleyen stop" çıkışını
bilimsel olarak değerlendirmek. **Emir kapısı NO-GO; bu belge onu değiştirmez.**

## Yöntem
- Veri: 7 yıllık BTC/USDT 4h OHLCV (Kaggle, 2018–2025, 18.513 bar).
- Giriş: RSI(2) < 10 (klasik dip; tüm politikalar için AYNI).
- Maliyet: tur başına %0,30 (komisyon + kayma).
- Zaman aşımı: 60 bar. ATR(14), ilk stop 1,5 ATR.

## Sonuçlar (aynı giriş, farklı çıkış)
| Politika | n | Toplam net | Ort/işlem | Kazanma | Kâr faktörü |
|---|---:|---:|---:|---:|---:|
| A sabit stop + zaman | 644 | +%5,5 | +%0,009 | 25,5% | 1,003 |
| B izleyen 2 ATR | 1269 | +%1.319,0 | +%1,039 | 32,5% | 1,634 |
| C başabaş + izleyen | 1194 | +%1.277,7 | +%1,070 | 33,7% | 1,627 |
| D bracket 1R/2R | 1017 | −%325,7 | −%0,320 | 34,0% | 0,854 |
| E kısmi TP + izleyen | 644 | −%139,3 | −%0,216 | 26,4% | 0,884 |

## Dayanıklılık kontrolü (kritik)
B ve C'nin yıl bazında toplamı:
- **B:** 2018 **+%1.397,4** · 2019 −8,5 · 2020 +119,9 · 2021 −35,8 · 2022 −99,2 ·
  2023 +16,5 · 2024 +23,8 · 2025 −22,7 · 2026 −72,6 → pozitif yıl **4/9**
- **C:** 2018 **+%1.364,1** · 2019 +13,2 · 2020 +107,8 · 2021 −70,8 · 2022 −113,4 ·
  2023 +52,5 · 2024 +12,5 · 2025 −28,2 · 2026 −60,0 → pozitif yıl **5/9**

**Yorum:** görünen avantaj neredeyse tamamen 2018'e bağlı. 2018 hariç iki politika
da negatiftir. Bu, canlı kâğıt defterimizdeki negatif sonuçla tutarlıdır.

## Karar
- İzleyen stop, sabit stop ve bracket'a göre daha iyi görünse de **kanıtlanmış
  edge değildir**; parametre değiştirmek overfit riski taşır.
- Motorun mevcut çıkış politikası **değiştirilmedi** (kanıt yok).
- Öncelik giriş kalitesinde: rejim filtresi, maliyet sonrası beklenen getiri,
  tek yıl/tek coine bağımlılık testi (her yeni kural için yıl bazında split zorunlu).
- Her yeni strateji önerisi için kabul şartı: en az 2/3 yılda pozitif + OOS pozitif.
