# ULUSLARARASILAŞMA DURUMU (F0–F5)

Son güncelleme: 13.12.2026 · Emir kapısı: **NO-GO** (bu belge onu değiştirmez)

| Faz | Durum | Yapılanlar | Kalanlar |
|---|---|---|---|
| **F0** i18n altyapısı | ✅ | Panel `ui/i18n.py`, Flutter ARB + gen-l10n, dil seçici, kalıcı tercih | — |
| **F1** İngilizce çeviri | ✅ (panel) · 🟡 (mobil) | 48/48 panel sayfası + tüm tooltip'ler; `locales/en.json` 1433+ kayıt; kapsam ve biçim testleri | Mobilde 11 ARB anahtarı var; 72 Dart dosyasında ~428 Türkçe literal |
| **F2** Para soyutlaması + 2. borsa | 🟡 | `quote_currency` (taban/quote, çevrim, USDTRY gerçek kaynak), `borsa_adapter` (Binance/Bybit/OKX/Kraken herkese açık), fiyat çapraz doğrulamaya OKX kaynağı | Gerçek emir yönlendirmesi (API anahtarı + borsa seçimi gerekir); TRY bağımlılığının kalan sayfalarda azaltılması |
| **F3** Yasal metinler | 🟡 | TR/EN risk uyarısı, koşullar, KVKK/GDPR; uygulama içi kabul + append-only kayıt; `/privacy` ve `/terms` HTML uçları | Hukuk incelemesi, veri sorumlusu bilgisi, yayın URL'si |
| **F4** İmzalı dağıtım | 🟡 | Release keystore + doğrulanmış imza; imzalı APK ve **AAB**; mağaza metinleri (tr/en/de/ar); veri güvenliği formu | Play geliştirici hesabı + yükleme; Windows EXE kod imzası |
| **F5** RTL + ek diller | ✅ (panel/mobil) | tr/en/de/ar sözlükleri; Arapça panelde RTL CSS (`ui/rtl.py`); mobil RTL Flutter'da otomatik | Çevirilerin insan incelemesi |

## Bu turda eklenen modüller
- `ui/locale_format.py` — locale'e duyarlı para/yüzde/tarih + saat dilimi (Babel, zoneinfo)
- `ui/rtl.py` — Arapça için panel RTL katmanı
- `ui/borsa_adapter.py` — anahtarsız çok borsa fiyat adapteri (OKX çapraz doğrulamaya bağlandı)
- `ui/ulke_vergi.py` — ülke profilleri (para birimi, lot yöntemi, saat dilimi) + vergi görünümü
- `ui/yasal_sayfa.py` — gizlilik/koşullar HTML (`/privacy`, `/terms`)
- `/tax/lots?ulke=TR` ülke parametresi

## Öncelikli kalan
1. **Mobil çeviri**: ARB anahtarlarını genişletip 428 literalı taşımak (büyük mekanik iş).
2. Panelde kalan TRY biçimlerinin `locale_format.para` ile değiştirilmesi.
3. Hukuk incelemesi ve mağaza hesabı (dış iş).
